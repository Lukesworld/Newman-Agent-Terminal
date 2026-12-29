#!/usr/bin/env python3
"""Strict reciprocal review evidence. Valid labels are not identity or write authority."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import urllib.error
import urllib.request

from publisher_preflight import NoRedirect

SCHEMA = "nat-reciprocal-review-v1"
RECOVERY_SCHEMA = "nat-reciprocal-recovery-v1"
REBASELINE_SCHEMA = "nat-reciprocal-rebaseline-v1"
RECOVERY_PROOF_FIELDS = {"commit", "run_id"}
MAX_ANCESTORS = 32
MAX_LIST_ROWS = 100
REPO = "Lukesworld/Newman-Agent-Terminal"
BRANCH = "nat-controller-lab-v2"
WORKFLOW_ID = 472341849
RUN_LIST = (f"/actions/workflows/{WORKFLOW_ID}/runs?branch={BRANCH}"
            "&head_sha={}&per_page=100")
TERMINAL_CONCLUSIONS = frozenset({"success", "failure", "neutral", "cancelled", "skipped",
                                  "timed_out", "action_required", "stale", "startup_failure"})
MAX_RECORD = 32768
MAX_TEXT = 4096
TEXT_FIELDS = ("claim_challenged", "falsification_method", "evidence", "priority_comparison",
               "next_challenge", "limitations")
FIELDS = {"schema", "parent_commit", "reviewer", "counterpart", "previous_verified", "verdict", *TEXT_FIELDS}
PROOF_FIELDS = {"commit", "run_id", "artifact_id", "archive_sha256"}
REBASELINE_PROOF_FIELDS = RECOVERY_PROOF_FIELDS | {"latest_attempt"}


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
    if type(obj) is not dict or set(obj) != FIELDS or obj["schema"] not in (SCHEMA, RECOVERY_SCHEMA, REBASELINE_SCHEMA):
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
    rebaseline = obj["schema"] == REBASELINE_SCHEMA
    expected_fields = RECOVERY_PROOF_FIELDS if recovery else (REBASELINE_PROOF_FIELDS if rebaseline else PROOF_FIELDS)
    if (type(proof) is not dict or set(proof) != expected_fields
            or not _hex(proof["commit"], 40) or not _id(proof["run_id"])
            or (not recovery and not rebaseline and (not _hex(proof["archive_sha256"], 64) or not _id(proof["artifact_id"])))):
        raise ValueError("Invalid previous verification evidence")
    if rebaseline and (proof["commit"] != parent or type(proof["latest_attempt"]) is not int
                       or not 2 <= proof["latest_attempt"] <= 99):
        raise ValueError("Rebaseline must bind immediate parent and exact failed rerun attempt")
    return obj


def get(path):
    """Public exact-repository metadata only; no token or redirect."""
    if (re.fullmatch(r"/actions/(runs|artifacts)/[1-9][0-9]{0,19}", path) is None
            and re.fullmatch(r"/actions/runs/[1-9][0-9]{0,19}/attempts/1", path) is None
            and re.fullmatch(r"/actions/runs/[1-9][0-9]{0,19}/artifacts\?per_page=100", path) is None
            and re.fullmatch(re.escape(RUN_LIST).replace(r"\{\}", "[0-9a-f]{40}"), path) is None):
        raise ValueError("Unexpected audit path")
    url = "https://api.github.com/repos/" + REPO + path
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "NAT-reciprocal-review/1"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=15) as response:
        if "?" in path and response.headers.get("Link"):
            raise ValueError("Paginated official metadata is not complete in one bounded response")
        raw = response.read(512001)
    if len(raw) > 512000:
        raise ValueError("Audit response exceeds bounds")
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=_constant)


def _run_metadata(row, commit, *, expected_attempt=1):
    """Validate every row, refusing unresolved or rerun histories rather than downgrading."""
    if (type(row) is not dict or type(row.get("id")) is not int or not _id(str(row["id"]))
            or type(row.get("workflow_id")) is not int or row["workflow_id"] != WORKFLOW_ID
            or type(row.get("repository")) is not dict or row["repository"].get("full_name") != REPO
            or type(row.get("head_repository")) is not dict or row["head_repository"].get("full_name") != REPO
            or row.get("status") != "completed" or type(row.get("conclusion")) is not str
            or row["conclusion"] not in TERMINAL_CONCLUSIONS
            or row.get("head_sha") != commit or row.get("head_branch") != BRANCH
            or type(row.get("run_number")) is not int or not _id(str(row["run_number"]))
            or type(row.get("run_attempt")) is not int or row["run_attempt"] != expected_attempt):
        raise ValueError("Invalid official workflow run provenance")
    return row


def _complete_list(listing, key):
    if type(listing) is not dict:
        raise ValueError("Invalid official metadata list")
    rows, total = listing.get(key), listing.get("total_count")
    if type(rows) is not list or type(total) is not int or not 0 <= total == len(rows) <= MAX_LIST_ROWS:
        raise ValueError("Incomplete official metadata list")
    return rows


def select_latest_run(record, history):
    """Select by first-parent proximity, then official run number; never fall back
    to older evidence just because the nearest verified archive is unavailable.
    All official lists up through the claimed evidence ancestor must be complete.
    """
    proof = record["previous_verified"]
    for commit in history:
        rows = _complete_list(get(RUN_LIST.format(commit)), "workflow_runs")
        runs = [_run_metadata(row, commit) for row in rows]
        if len({row["id"] for row in runs}) != len(runs):
            raise ValueError("Duplicate workflow run ID")
        if len({row["run_number"] for row in runs}) != len(runs):
            raise ValueError("Ambiguous workflow run number")
        eligible = [row for row in runs if row["conclusion"] == "success"]
        if eligible:
            newest = max(eligible, key=lambda row: row["run_number"])
            if commit != proof["commit"] or str(newest["id"]) != proof["run_id"]:
                raise ValueError("Prior evidence is not the newest eligible first-parent run")
            return newest
        if commit == proof["commit"]:
            break
    raise ValueError("No eligible official run at claimed evidence ancestor")


def verify_remote(record):
    """Check recorded prior run/artifact against read-only official API metadata.

    These checks bind metadata, not ZIP contents or the reviewer's actual identity.
    Archive download and digest verification remain separate independent steps.
    """
    if record["schema"] == REBASELINE_SCHEMA:
        return verify_rebaseline(record)
    proof = record["previous_verified"]
    history = verify_ancestry(record, record["parent_commit"])
    selected = select_latest_run(record, history)
    run = _run_metadata(get("/actions/runs/" + proof["run_id"]), proof["commit"])
    if (run["id"] != selected["id"] or run["run_number"] != selected["run_number"]
            or run["run_attempt"] != selected["run_attempt"] or run["conclusion"] != "success"):
        raise ValueError("Prior official run provenance mismatch")
    evidence = verify_evidence(record)
    # This second bounded pass detects currently observable metadata changes while
    # verification was in progress. GitHub public metadata is not an atomic snapshot.
    repeated = select_latest_run(record, history)
    if (repeated["id"], repeated["run_number"], repeated["run_attempt"]) != (
            selected["id"], selected["run_number"], selected["run_attempt"]):
        raise ValueError("Prior run selection changed during verification")
    if verify_evidence(record) != evidence:
        raise ValueError("Prior archive state changed during verification")
    return evidence


def verify_rebaseline(record):
    """Explicitly recover ONLY the immediate parent's original successful attempt.

    A later terminal failed rerun is never accepted as authority. No older
    ancestor is eligible, and no original first-attempt live artifact may
    exist. Current full read-only verification is mandatory.
    """
    proof = record["previous_verified"]
    parent = record["parent_commit"]
    verify_ancestry(record, parent)
    if proof["commit"] != parent:
        raise ValueError("Rebaseline cannot select an older ancestor")
    expected_id = int(proof["run_id"])
    expected_attempt = proof["latest_attempt"]
    def observe():
        rows = _complete_list(get(RUN_LIST.format(parent)), "workflow_runs")
        runs = [_run_metadata(row, parent, expected_attempt=expected_attempt
                              if type(row) is dict and row.get("id") == expected_id else 1)
                for row in rows]
        if not runs or len({r["id"] for r in runs}) != len(runs) or len({r["run_number"] for r in runs}) != len(runs):
            raise ValueError("Ambiguous or missing immediate-parent run history")
        latest = max(runs, key=lambda row: row["run_number"])
        if (latest["id"] != expected_id or latest["run_attempt"] != expected_attempt
                or latest["conclusion"] != "failure"):
            raise ValueError("Rebaseline is only for newest terminal failed rerun")
        detail = _run_metadata(get("/actions/runs/" + proof["run_id"]), parent,
                               expected_attempt=expected_attempt)
        if (detail["id"],detail["run_number"],detail["conclusion"]) != (latest["id"],latest["run_number"],"failure"):
            raise ValueError("Latest failed rerun changed")
        original = _run_metadata(get("/actions/runs/" + proof["run_id"] + "/attempts/1"), parent)
        if (original["id"],original["run_number"],original["conclusion"]) != (latest["id"],latest["run_number"],"success"):
            raise ValueError("Original first attempt not independently successful")
        # Existing fail-closed recovery check refuses an original live artifact,
        # labels missing evidence honestly, and requires complete metadata.
        return verify_recovery(record)
    evidence = observe()
    if observe() != evidence:
        raise ValueError("Rebaseline metadata changed")
    return {**evidence, "evidence_mode": "rerun-rebaseline-fresh-revalidation-required",
            "original_attempt": 1, "failed_latest_attempt": expected_attempt}


def verify_evidence(record):
    if record["schema"] == RECOVERY_SCHEMA:
        return verify_recovery(record)
    proof = record["previous_verified"]
    run_id = int(proof["run_id"])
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
    rows = _complete_list(listing, "artifacts")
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
    if (not history or history[0] != parent or len(history) > MAX_ANCESTORS
            or any(not _hex(commit, 40) for commit in history) or len(set(history)) != len(history)
            or record["previous_verified"]["commit"] not in history):
        raise ValueError("Prior verified run is not in bounded first-parent history")
    return history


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
        # Diagnostic is bounded and fixed: no remote response body, token or URL.
        print("Reciprocal review rejected:", type(exc).__name__,
              "HTTP status "+str(exc.code) if isinstance(exc, urllib.error.HTTPError) else "")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
