#!/usr/bin/env python3
"""Read-only lab: actual NAT CLI self-edit -> exact verified receipt -> local Git.

The only source run on the host is the hash-pinned, already-installed development
baseline, with a fixed deterministic transport and no inherited credentials.
Candidate code runs only inside the existing no-network container harness.
Never publish remotely; the local receive-pack fixture is not GitHub authority.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import publication_gate as gate
import publisher_rehearsal as publisher
from run import IMAGE, test_source
from review_contract import _unique, _constant

FIXTURE = Path(__file__).with_name("runtime_fixture.py")
EXPECTED_RECIPE = "audit-structural-redaction-v1"

def fixture(base, candidate, scenario, mode, output=None):
    recipe = gate.select_recipe(base, EXPECTED_RECIPE)
    if not 0 < len(recipe.replacements) <= 2:
        raise ValueError("Fixture requires bounded reviewed replacements")
    config = dict(scenario=scenario, mode=mode, image=IMAGE,
                  base_sha256=gate.sha(base), candidate_sha256=gate.sha(candidate),
                  replacements=tuple((old.decode(), new.decode()) for old, new in recipe.replacements), candidate_output=output)
    return "CONFIG_DATA = " + repr(config) + "\n" + FIXTURE.read_text(encoding="utf-8")

def exercise_edit(base, candidate, mode):
    if gate.sha(base) != gate.STRICT_HASH or candidate != gate.derive(base, EXPECTED_RECIPE):
        raise ValueError("Only the exact installed baseline and reviewed recipe may be exercised")
    if mode not in ("review", "docker"):
        raise ValueError("Unrecognized fixture mode")
    with tempfile.TemporaryDirectory(prefix="nat-runtime-host-") as td:
        root = Path(td)
        (root / "nat.py").write_bytes(base)
        generated = root / "generated.py"
        (root / "fixture.py").write_text(fixture(base, candidate, "edit", mode, str(generated)), encoding="utf-8")
        env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL") if k in os.environ}
        env["HOME"] = str(root)
        # Python isolated mode; no user site packages and no inherited tokens.
        result = subprocess.run([sys.executable, "-I", "-B", str(root / "fixture.py")],
            cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=95)
        if result.returncode != 0:
            # Fixture is fixed and synthetic; bounded diagnostic excludes raw provider responses.
            print(result.stderr.decode("utf-8", errors="replace")[-1500:], file=sys.stderr)
            raise ValueError("Actual NAT runtime fixture failed")
        if len(result.stdout) > 4096:
            raise ValueError("Unexpected runtime evidence size")
        packet = json.loads(result.stdout, object_pairs_hook=_unique, parse_constant=_constant)
        if (generated.read_bytes() != candidate or packet.get("candidate_sha256") != gate.sha(candidate)
                or packet.get("exec_verified") is not (mode == "docker")
                or packet.get("mock_requests") != 8 or packet.get("network_requests") != 0):
            raise ValueError("Runtime candidate or evidence mismatched")
        return packet

def run_cycle(base, receipt, *, base_commit, main_commit, controller_commit, run_id):
    candidate = gate.validate_receipt(receipt, base, actual_development=base_commit,
        actual_main=main_commit, expected_controller=controller_commit, expected_run_id=run_id)
    if receipt["recipe_id"] != EXPECTED_RECIPE:
        raise ValueError("Runtime fixture only covers this reviewed recipe")
    # Actual NAT development actions run in the pinned baseline; exec invokes
    # NAT's real Docker command path. The exact bytes written are compared.
    runtime = exercise_edit(base, candidate, "docker")
    # Candidate is imported only in the trusted restricted Docker harness.
    candidate_harness = fixture(base, candidate, "candidate", "review")
    if test_source(candidate.decode(), candidate_harness) is not True:
        raise ValueError("Candidate runtime controls failed in isolation")
    # Same exact source pair, but synthetic local commit IDs, not real GitHub refs.
    local = publisher.rehearse(base_bytes=base, candidate_bytes=candidate)
    concurrent = publisher.rehearse("concurrent", base_bytes=base, candidate_bytes=candidate)
    stop_race = publisher.rehearse("stop", base_bytes=base, candidate_bytes=candidate)
    installed = local["disposable_development_commit"]
    if (local["accepted_count"] != 1 or local["denied_count"] != 16
            or local["candidate_sha256"] != gate.sha(candidate)
            or concurrent["successful_ref_updates"] != 1
            or not concurrent["concurrent_stale_ref_rejected"]
            or not stop_race["stop_race_counterexample"]
            or stop_race["source_sha256"] != gate.sha(candidate)):
        raise ValueError("Local transaction invariant failed")
    # Re-evaluate installed bytes after the local ref read-back. The registry
    # is exhausted, so no provider request or new transaction is necessary.
    no_work = gate.verify(candidate, base_commit=installed, main_commit=main_commit,
                          controller_commit=controller_commit, run_id=run_id)
    if no_work["status"] != "no-candidate" or no_work["candidate_sha256"] is not None:
        raise ValueError("Restart did not recognize exhausted reviewed registry")
    try:
        gate.validate_receipt(receipt, candidate, actual_development=installed,
            actual_main=main_commit, expected_controller=controller_commit, expected_run_id=run_id)
    except ValueError:
        replay_rejected = True
    else:
        raise ValueError("Old receipt replay accepted")
    return {
        "schema": "nat-bounded-runtime-cycle-v1", "repository": gate.REPOSITORY,
        "controller_commit": controller_commit, "run_id": run_id,
        "actual_development_base": base_commit, "actual_main": main_commit,
        "publication_receipt_sha256": receipt["receipt_sha256"],
        "baseline_sha256": gate.sha(base), "candidate_sha256": gate.sha(candidate),
        "runtime": runtime, "candidate_runtime": {
            "isolated_positive_exit": True, "harness_sha256": gate.sha(candidate_harness.encode()),
            "candidate_nonfinite_rejections": 3, "no_work_actions": 2,
            "http429_requests": 1, "step_limit_actions": 2, "mock_requests": 8,
        },
        "disposable_publication": local, "concurrent": concurrent,
        "inflight_stop_reconciliation": stop_race, "restart_no_work": no_work,
        "old_receipt_replay_rejected": replay_rejected,
        "mock_requests_total": 16, "live_inference_calls": 0,
        "remote_write_authorized": False, "production_deployment": False,
        "limitation": "Scripted provider not autonomous discovery; receipt verifier and local hook not independent hosted authority.",
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-file", required=True)
    p.add_argument("--receipt", required=True)
    args = p.parse_args()
    if (os.environ.get("GITHUB_REPOSITORY") != gate.REPOSITORY
            or os.environ.get("GITHUB_REF") != gate.LAB_REF
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
        p.error("First-attempt read-only engineering lab required")
    root = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    base = gate._bounded_runner_file(args.base_file, root)
    receipt = json.loads(gate._bounded_runner_file(args.receipt, root),
                         object_pairs_hook=_unique, parse_constant=_constant)
    # Context comes from exact refs fetched by the workflow, not from receipt.
    def ref(name):
        return subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "--verify", name],
                                       text=True, timeout=10).strip()
    packet = run_cycle(base, receipt, base_commit=ref("refs/nat-proof/development"),
        main_commit=ref("refs/nat-proof/main"), controller_commit=os.environ["GITHUB_SHA"],
        run_id=os.environ["GITHUB_RUN_ID"])
    print(gate.canonical(packet).decode("ascii"))

if __name__ == "__main__":
    main()
