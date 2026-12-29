#!/usr/bin/env python3
"""Offline verification of an externally attested NAT publication artifact.

The caller must independently verify the GitHub run, attempt, artifact digest,
controller commit and current branch heads. This module does not fetch those
facts or authorize a ref update; it only binds them to reviewed candidate bytes.
"""
import argparse
import hashlib
import hmac
import io
import json
import os
import re
import stat
import zipfile
import zlib

import publication_gate as gate

MAX_ARCHIVE = 128 * 1024
MAX_MEMBER = 64 * 1024
MEMBERS = {"handoff.json", "publication.json"}
OUTCOME_KEYS = (
    "policy_result", "acceptance_result", "acceptance_docker_result",
    "compile_result", "smoke_result", "publication_result", "report_result",
)
HANDOFF_SCHEMA = "nat-engineering-handoff-v1"
NEXT_OPERATOR = (
    "Read this packet, inspect the referenced commit and tests, then choose one "
    "bounded engineering task. Confirm current branch head before committing."
)
POLICY = (
    "Remote read-only verification; disposable local Git rehearsal only; "
    "zero inference calls, no credentials, paid upgrades, remote branch writes, "
    "production deployment, or autonomous execution authorization conveyed by this packet."
)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _require_string(value, pattern, label):
    if type(value) is not str or not re.fullmatch(pattern, value):
        raise ValueError("Invalid " + label)


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = value
    return obj


def _reject_constant(_):
    raise ValueError("Nonfinite JSON constant")


def _parse_object(raw):
    try:
        obj = json.loads(raw.decode("utf-8", "strict"),
                         object_pairs_hook=_unique_object,
                         parse_constant=_reject_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError("Malformed JSON object") from exc
    if type(obj) is not dict:
        raise ValueError("JSON object required")
    return obj


def _read_archive(raw):
    # Standard GitHub ZIPs end at the zero-comment EOCD; no prefix or suffix.
    if raw[:4] != b"PK\x03\x04" or raw[-22:-18] != b"PK\x05\x06" or raw[-2:] != b"\0\0":
        raise ValueError("Noncanonical ZIP envelope")
    try:
        with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
            entries = archive.infolist()
            if (archive.comment or len(entries) != 2 or
                    {item.filename for item in entries} != MEMBERS):
                raise ValueError("Unexpected ZIP members")
            data = {}
            for item in entries:
                mode = stat.S_IFMT((item.external_attr >> 16) & 0xffff)
                if (item.orig_filename != item.filename or item.is_dir() or
                        mode not in (0, stat.S_IFREG) or item.flag_bits & 1 or
                        item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) or
                        not 0 < item.file_size <= MAX_MEMBER or
                        not 0 < item.compress_size <= MAX_ARCHIVE):
                    raise ValueError("Invalid ZIP member")
                # Never extract a file. Read only a bounded decompressed stream.
                with archive.open(item, "r") as handle:
                    body = handle.read(MAX_MEMBER + 1)
                if len(body) != item.file_size or len(body) > MAX_MEMBER:
                    raise ValueError("Invalid ZIP member size")
                data[item.filename] = body
            return data
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError, zlib.error) as exc:
        raise ValueError("Invalid ZIP archive") from exc


def verify_artifact(archive, base, *, expected_archive_sha256,
                    expected_controller, expected_run_id, actual_development,
                    actual_main):
    """Return exact reviewed bytes; raise ValueError on any failed binding.

    All expected values and base bytes must come from fresh, trusted GitHub
    evidence outside the archive. An archive's own assertions are not proof.
    """
    _require_string(expected_archive_sha256, r"[0-9a-f]{64}", "artifact digest")
    for value, label in ((expected_controller, "controller commit"),
                         (actual_development, "development commit"),
                         (actual_main, "main commit")):
        _require_string(value, r"[0-9a-f]{40}", label)
    _require_string(expected_run_id, r"[1-9][0-9]{0,19}", "run ID")
    if type(base) is not bytes or not 0 < len(base) <= gate.MAX_SOURCE:
        raise ValueError("Bounded exact base bytes required")
    if type(archive) is not bytes or not 0 < len(archive) <= MAX_ARCHIVE:
        raise ValueError("Bounded ZIP bytes required")
    if not hmac.compare_digest(_sha(archive), expected_archive_sha256):
        raise ValueError("Artifact digest mismatch")

    files = _read_archive(archive)
    handoff_raw, receipt_raw = files["handoff.json"], files["publication.json"]
    handoff = _parse_object(handoff_raw)
    operator = handoff.get("operator_label")
    if type(operator) is not str or operator not in ("owner", "dot", "chatgpt", "push"):
        raise ValueError("Invalid operator label")
    if handoff.get("verified") is not True:
        raise ValueError("Handoff not verified")
    outcomes = handoff.get("outcomes")
    if (type(outcomes) is not dict or set(outcomes) != set(OUTCOME_KEYS) or
            any(type(value) is not str or value != "success" for value in outcomes.values())):
        raise ValueError("Missing, extra or failed outcome")
    # Reconstruct the exact current workflow emitter format (ordered, indented
    # JSON and one final LF); equality by bytes also prevents bool/int aliasing.
    expected_handoff = {
        "schema": HANDOFF_SCHEMA, "repository": gate.REPOSITORY,
        "ref": gate.LAB_REF, "commit": expected_controller,
        "run_id": expected_run_id, "run_attempt": "1",
        "operator_label": operator,
        "run_url": f"https://github.com/{gate.REPOSITORY}/actions/runs/{expected_run_id}",
        "outcomes": {key: "success" for key in OUTCOME_KEYS},
        "verified": True, "next_operator": NEXT_OPERATOR, "policy": POLICY,
        "publication_receipt_sha256": _sha(receipt_raw),
    }
    if handoff_raw != (json.dumps(expected_handoff, indent=2) + "\n").encode("ascii"):
        raise ValueError("Handoff differs from exact expected evidence")

    receipt = _parse_object(receipt_raw)
    if receipt.get("status") != "candidate":
        raise ValueError("Publication requires a candidate receipt")
    try:
        if receipt_raw != gate.canonical(receipt) + b"\n":
            raise ValueError("Noncanonical publication receipt")
        candidate = gate.validate_receipt(
            receipt, base, actual_development=actual_development,
            actual_main=actual_main, expected_controller=expected_controller,
            expected_run_id=expected_run_id,
        )
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError) as exc:
        raise ValueError("Publication evidence rejected") from exc
    if (type(candidate) is not bytes or not 0 < len(candidate) <= gate.MAX_SOURCE or
            candidate == base or receipt.get("candidate_sha256") != _sha(candidate)):
        raise ValueError("Candidate bytes mismatch")
    return candidate


def _bounded_file(path, limit):
    # Operator-provided paths only; no symlink, FIFO, device or unbounded read.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("Expected bounded regular file")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            data = handle.read(limit + 1)
        if len(data) != info.st_size or len(data) > limit:
            raise ValueError("File length changed during read")
        return data
    finally:
        os.close(fd)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact", required=True)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--lab-commit", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--development-sha", required=True)
    p.add_argument("--main-sha", required=True)
    p.add_argument("--base-file", required=True)
    args = p.parse_args(argv)
    try:
        candidate = verify_artifact(
            _bounded_file(args.artifact, MAX_ARCHIVE),
            _bounded_file(args.base_file, gate.MAX_SOURCE),
            expected_archive_sha256=args.archive_sha256,
            expected_controller=args.lab_commit, expected_run_id=args.run_id,
            actual_development=args.development_sha, actual_main=args.main_sha,
        )
        print(json.dumps({"candidate_sha256": _sha(candidate),
                          "candidate_bytes": len(candidate)}, sort_keys=True))
        return 0
    except (ValueError, OSError) as exc:
        print("Artifact verification rejected:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
