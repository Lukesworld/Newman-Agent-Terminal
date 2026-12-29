#!/usr/bin/env python3
"""Strict reciprocal review evidence. Valid labels are not identity or write authority."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import urllib.request

from publisher_preflight import NoRedirect

SCHEMA = "nat-reciprocal-review-v1"
RECOVERY_SCHEMA = "nat-reciprocal-recovery-v1"
RECOVERY_PROOF_FIELDS = {"commit", "run_id"}
MAX_ANCESTORS = 32
REPO = "Lukesworld/Newman-Agent-Terminal"
BRANCH = "nat-controller-lab-v2"
WORKFLOW_ID = 472341849
MAX_RECORD = 32768
MAX_TEXT = 4096
TEXT_FIELDS = ("claim_challenged", "falsification_method", "evidence", "priority_comparison",
               "next_challenge", "limitations")
FIELDS = {"schema", "parent_commit", "reviewer", "counterpart", "previous_verified", "verdict", *TEXT_FIELDS}
PROOF_FIELDS = {"commit", "run_id", "artifact_id", "archive_sha256"}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("Nonstandard JSON constant")


def _hex(value, length):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{%d}" % length, value) is not None


def _id(value):
    return type(value) is str and re.fullmatch(r"[1-9][0-9]{0,19}", value) is not None


def _text(value):
    return (type(value) is str and bool(value.strip()) and len(value.encode("utf-8")) <= MAX_TEXT
            and all(c.isprintable() or c in "\n\t" for c in value))


def validate(raw, parent):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_RECORD or not _hex(parent, 40):
        raise ValueError("Invalid bounded record or parent")
    obj = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_unique,
                     parse_constant=_constant)
    if type(obj) is not dict or set(obj) != FIELDS or obj["schema"] not in (SCHEMA, RECOVERY_SCHEMA):
        raise ValueError("Unexpected review schema or fields")
    if obj["parent_commit"] != parent:
        raise ValueError("Stale review parent")
    if (obj["reviewer"] not in ("dot", "chatgpt") or obj["counterpart"] not in ("dot", "chatgpt")
            or obj["reviewer"] == obj["counterpart"]):
        raise ValueError("Reciprocal reviewer labels required")
    if obj["verdict"] not in ("supported", "qualified", "rejected"):
        raise ValueError("Invalid review verdict")
    if any(not _text(obj[field]) for field in TEXT_FIELDS):
        raise ValueError("Missing or invalid bounded review text")
    if len({obj[field].strip() for field in TEXT_FIELDS}) != len(TEXT_FIELDS):
        raise ValueError("Repeated review boilerplate")
    proof = obj["previous_verified"]
    recovery = obj["schema"] == RECOVERY_SCHEMA
    if (type(proof) is not dict or set(proof) != (RECOVERY_PROOF_FIELDS if recovery else PROOF_FIELDS)
            or not _hex(proof["commit"], 40) or not _id(proof["run_id"])
            or (not recovery and (not _hex(proof["archive_sha256"], 64) or not _id(proof["artifact_id"])))):
        raise ValueError("Invalid previous verification evidence")
    return obj


def get(path):
    """Public exact-repository metadata only; no token or redirect."""
    if (re.fullmatch(r"/actions/(runs|artifacts)/[1-9][0-9]{0,19}", path) is None
            and re.fullmatch(r"/actions/runs/[1-9][0-9]{0,19}/artifacts\?per_page=100", path) is None):
        raise ValueError("Unexpected audit path")
    url = "https://api.github.com/repos/" + REPO + path
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "NAT-reciprocal-review/1"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=15) as response:
        raw = response.read(512001)
    if len(raw) > 512000:
        raise ValueError("Audit response exceeds bounds")
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=_constant)


def verify_remote(record):
    """Check recorded prior run/artifact against read-only official API metadata.

    These checks bind metadata, not ZIP contents or the reviewer's actual identity.
    Archive download and digest verification remain separate independent steps.
    """
    proof = record["previous_verified"]
    run_id = int(proof["run_id"])
    run = get("/actions/runs/" + proof["run_id"])
    if (type(run) is not dict or type(run.get("id")) is not int or run["id"] != run_id
            or type(run.get("workflow_id")) is not int or run["workflow_id"] != WORKFLOW_ID
            or type(run.get("repository")) is not dict or run["repository"].get("full_name") != REPO
            or type(run.get("head_repository")) is not dict or run["head_repository"].get("full_name") != REPO
            or run.get("status") != "completed" or run.get("conclusion") != "success"
            or run.get("head_sha") != proof["commit"] or run.get("head_branch") != BRANCH
            or type(run.get("run_attempt")) is not int or run["run_attempt"] != 1):
        raise ValueError("Prior official run provenance mismatch")
    if record["schema"] == RECOVERY_SCHEMA:
        return verify_recovery(record)
    artifact_id = int(proof["artifact_id"])
    artifact = get("/actions/artifacts/" + proof["artifact_id"])
    if type(artifact) is not dict:
        raise ValueError("Invalid prior artifact metadata")
    linked = artifact.get("workflow_run")
    if (type(artifact.get("id")) is not int or artifact["id"] != artifact_id
            or artifact.get("name") != "nat-engineering-handoff-" + proof["run_id"] + "-1"
            or artifact.get("digest") != "sha256:" + proof["archive_sha256"]
            or artifact.get("expired") is not False or type(linked) is not dict
            or type(linked.get("id")) is not int or linked["id"] != run_id
            or linked.get("head_sha") != proof["commit"] or linked.get("head_branch") != BRANCH):
        raise ValueError("Prior official artifact provenance mismatch")
    return {"run_id": proof["run_id"], "artifact_id": proof["artifact_id"], "commit": proof["commit"],
            "metadata_verified": True, "archive_bytes_verified": False}


def verify_recovery(record):
    """Recover coordination, never reconstruct or bless unavailable archive bytes.

    A successful old run is only historical run metadata. No live handoff archive
    may exist; a missing artifact might have been deleted, not necessarily expired.
    Current full lab verification must still run, without write authority.
    """
    proof = record["previous_verified"]
    listing = get("/actions/runs/" + proof["run_id"] + "/artifacts?per_page=100")
    if type(listing) is not dict:
        raise ValueError("Invalid recovery artifact list")
    rows, total = listing.get("artifacts"), listing.get("total_count")
    if type(rows) is not list or type(total) is not int or not 0 <= total == len(rows) <= 100:
        raise ValueError("Incomplete recovery artifact list")
    expected = "nat-engineering-handoff-" + proof["run_id"] + "-1"
    matches = []
    for row in rows:
        if type(row) is not dict or type(row.get("name")) is not str:
            raise ValueError("Invalid artifact row")
        if row["name"] == expected:
            matches.append(row)
    if len(matches) > 1:
        raise ValueError("Ambiguous prior artifact")
    if matches:
        row = matches[0]
        linked = row.get("workflow_run")
        if (row.get("expired") is not True or type(linked) is not dict
                or type(linked.get("id")) is not int or linked["id"] != int(proof["run_id"])
                or linked.get("head_sha") != proof["commit"] or linked.get("head_branch") != BRANCH):
            raise ValueError("Live or mismatched prior artifact; recovery refused")
    return {"run_id": proof["run_id"], "commit": proof["commit"],
            "metadata_verified": True, "archive_bytes_verified": False,
            "artifact_metadata_verified": False,
            "evidence_mode": "fresh-revalidation-required",
            "archive_state": "expired" if matches else "missing-not-proven-expired"}


def verify_ancestry(record, parent):
    # The exact parent is already checked against HEAD^ by the workflow. A
    # bounded first-parent history supports recovery after failed lab commits.
    history = subprocess.run(
        ["git", "--no-replace-objects", "rev-list", "--first-parent",
         "--max-count=" + str(MAX_ANCESTORS), parent],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
    ).stdout.decode("ascii").splitlines()
    if not history or history[0] != parent or record["previous_verified"]["commit"] not in history:
        raise ValueError("Prior verified run is not in bounded first-parent history")


def _read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_RECORD:
            raise ValueError("Expected bounded regular review file")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(MAX_RECORD + 1)
        if len(raw) != info.st_size:
            raise ValueError("Review file changed size during read")
        return raw
    finally:
        os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--verify-remote", action="store_true")
    args = parser.parse_args(argv)
    try:
        record = validate(_read(Path(args.record)), args.parent)
        result = {"schema": record["schema"], "parent_commit": args.parent, "reviewer_label": record["reviewer"],
                  "counterpart_label": record["counterpart"], "verdict": record["verdict"],
                  "record_valid": True, "reviewer_identity_verified": False,
                  "remote_write_authorized": False, "prior_metadata_verified": False}
        if args.verify_remote:
            verify_ancestry(record, args.parent)
            proof = verify_remote(record)
            result["prior_metadata_verified"] = proof["metadata_verified"]
            result["prior_archive_bytes_verified"] = proof["archive_bytes_verified"]
            result["prior_artifact_metadata_verified"] = proof.get("artifact_metadata_verified", True)
            result["evidence_mode"] = proof.get("evidence_mode", "live-artifact-metadata")
            if "archive_state" in proof:
                result["archive_state"] = proof["archive_state"]
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, KeyError, OSError, TypeError, RecursionError, subprocess.SubprocessError) as exc:
        print("Reciprocal review rejected:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
