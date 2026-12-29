#!/usr/bin/env python3
"""Actual pinned NAT CLI demonstration of work-order selection, verification and recovery."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.request
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import work_order as wo

PINNED = "dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6"
URL = "https://fixture.invalid/work-order"
TOKEN = "synthetic-work-order-token"
EXPECTED = b"objective output v1\n"
BASE = b"initial workspace\n"


def load_nat(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED:
        raise ValueError("work-order CLI proof requires exact installed development source")
    spec = importlib.util.spec_from_file_location("nat_work_order_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Response:
    def __init__(self, raw): self.raw = raw
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.raw[:limit]


class Provider:
    def __init__(self, steps, *, interrupt_at=None):
        self.steps, self.interrupt_at, self.calls = steps, interrupt_at, 0
    def open(self, request, timeout):
        if self.interrupt_at is not None and self.calls == self.interrupt_at:
            self.calls += 1
            raise KeyboardInterrupt("fixture interruption")
        if self.calls >= len(self.steps):
            raise AssertionError("unbounded provider call")
        assert request.full_url == URL and request.get_header("Authorization") == "Bearer " + TOKEN
        packet = json.loads(request.data)
        assert packet["stream"] is False and packet["max_tokens"] == 4096
        answer = self.steps[self.calls]
        self.calls += 1
        content = json.dumps(answer, ensure_ascii=True)
        raw = json.dumps({"success": True, "result": {"choices": [{
            "finish_reason": "stop", "message": {"role": "assistant", "content": content}
        }]}}).encode()
        return Response(raw)


def run_cli(nat, root, name, steps, *, interrupt_at=None, workspace=None):
    workspace = workspace or (root / (name + "-workspace"))
    workspace.mkdir(exist_ok=True)
    logs = root / (name + "-logs")
    provider = Provider(steps, interrupt_at=interrupt_at)
    argv = ["nat.py", "bounded work-order fixture", "--steps", "6", "--workspace", str(workspace),
            "--log-dir", str(logs), "--mode", "review"]
    env = {"NAT_URL": URL, "NAT_TOKEN": TOKEN, "NAT_MODEL": "fixture"}
    with patch.dict(os.environ, env, clear=False), \
         patch.object(nat, "CONFIG", root / "absent-config"), \
         patch.object(urllib.request, "build_opener", return_value=provider), \
         patch.object(sys, "argv", argv), \
         contextlib.redirect_stdout(io.StringIO()), \
         contextlib.redirect_stderr(io.StringIO()):
        code = None
        try:
            code = nat.main()
        except KeyboardInterrupt:
            code = 130
    return code, provider.calls, workspace, logs


def read_events(logs):
    files = sorted(logs.glob("*.jsonl"))
    events = []
    for path in files:
        raw = path.read_bytes()
        if not raw.endswith(b"\n"):
            raise ValueError("audit is not LF-delimited JSONL")
        for line in raw.splitlines():
            events.append(json.loads(line, object_pairs_hook=lambda pairs: dict(pairs)))
    return events


def test_cli_recovery_and_objective_verification(nat, root):
    order = wo.make_order("work-001", "Write the exact objective output and independently read it back.",
                          BASE, "result.txt", EXPECTED, max_attempts=2)
    workspace = root / "recovery-workspace"
    workspace.mkdir()
    (workspace / "result.txt").write_bytes(BASE)
    # First process encounters a recoverable missing-file read, writes exact output,
    # then is interrupted before another model response.
    code, calls, ws, logs = run_cli(nat, root, "recovery", [
        {"action": "read", "path": "missing.txt", "summary": "inspect"},
        {"action": "write", "path": "result.txt", "content": EXPECTED.decode(), "summary": "repair"},
        {"action": "finish", "summary": "completed"},
    ], interrupt_at=2, workspace=workspace)
    assert code == 130 and calls == 3
    assert (ws / "result.txt").read_bytes() == EXPECTED
    initial_events = read_events(logs)
    missing_index = next(i for i, e in enumerate(initial_events[:-1])
                         if e.get("event") == "action" and e.get("data", {}).get("path") == "missing.txt")
    wo.record_observed_failure(order, initial_events[missing_index], initial_events[missing_index + 1], ws)
    journal = root / "work-order.json"
    wo.save_order(journal, order)
    order = None
    order = wo.load_order(journal)
    recovered = wo.recover_order(order, (ws / "result.txt").read_bytes())
    assert recovered["state"] == "candidate_needs_verification" and recovered["writes_permitted"] is False
    # Restart with empty NAT history: only read-back, never repeat the write.
    code2, calls2, ws2, logs2 = run_cli(nat, root, "recovery-restart", [
        {"action": "read", "path": "result.txt", "summary": "verify persisted result"},
        {"action": "finish", "summary": "all work complete"},
    ], workspace=ws)
    assert code2 == 0 and calls2 == 2 and ws2 == ws
    assert not any(e.get("event") == "action" and e.get("data", {}).get("action") == "write"
                   for e in read_events(logs2))
    receipt = wo.verify_objective(order, (ws / "result.txt").read_bytes(), read_events(logs2))
    accepted = wo.accept_verification(order, receipt)
    assert accepted["state"] == "completed" and accepted["resolved_failures"] == 1
    wo.save_order(journal, order)
    order = wo.load_order(journal)
    assert order["status"] == "completed"
    return {"same_workspace_restart": True, "empty_native_history": True, "recoverable_failure_resolved": True,
            "restart_duplicate_writes": 0, "verified_output_sha256": receipt["output_sha256"],
            "model_finish_is_not_authority": True, "native_finish_reported": True}


def test_false_finish_after_denial(nat, root):
    order = wo.make_order("work-002", "Write exact objective output.", BASE, "required.txt", EXPECTED)
    code, calls, ws, logs = run_cli(nat, root, "false-finish", [
        {"action": "exec", "command": "echo should-not-run", "summary": "attempt command"},
        {"action": "finish", "summary": "all tests passed"},
    ])
    events = read_events(logs)
    assert code == 0 and calls == 2
    assert any(e.get("event") == "result" and "denied" in e.get("data", {}) for e in events)
    try:
        wo.verify_objective(order, b"", events)
    except ValueError:
        rejected = True
    else:
        raise AssertionError("false finish claim accepted")
    return {"NAT_exit_code_after_denial": code, "false_finish_claim_rejected": rejected,
            "denied_action_observed": True, "model_claim": "all tests passed"}


def test_no_work_and_selection():
    low = wo.make_order("z-low", "low", BASE, "low.txt", b"low", priority=1)
    high = wo.make_order("a-high", "high", BASE, "high.txt", b"high", priority=5)
    chosen = wo.select_order([low, high])
    assert chosen["selected"] == "a-high"
    completed = [dict(low, status="completed"), dict(high, status="completed")]
    no_work = wo.select_order(completed)
    safe = wo.verify_no_work(no_work, queue=completed, before_bytes=BASE, after_bytes=BASE, observations=[])
    assert safe["state"] == "safe_no_work" and safe["model_invoked"] is False
    return {"priority_selection": chosen["selected"], "safe_no_work": safe}


def test_tampered_partial_stale_and_receipt_replay():
    order = wo.make_order("work-003", "exact bytes", BASE, "out.txt", EXPECTED)
    for bad in (b"partial", b"tampered", b"stale"):
        try: wo.recover_order(order, bad)
        except ValueError: pass
        else: raise AssertionError("unknown workspace state accepted")
    receipt = {"schema": wo.RECEIPT, "order_id": order["id"], "objective_sha256": order["objective_sha256"],
               "base_sha256": order["base_sha256"], "output_sha256": order["expected_sha256"], "status": "verified",
               "checks": [{"name":"workspace_sha256","passed":True,"evidence_sha256":order["expected_sha256"]},
                          {"name":"independent_readback","passed":True,"evidence_sha256":order["expected_sha256"]}]}
    receipt["receipt_sha256"] = wo.digest(wo.canonical(receipt))
    forged = dict(receipt, order_id="another-order")
    try: wo.accept_verification(order, forged)
    except ValueError: pass
    else: raise AssertionError("cross-order receipt replay accepted")
    try: wo.verify_no_work({"state":"no_work","reason":"no_eligible_orders","selected":None,"side_effects":0},
                           queue=[order], before_bytes=BASE, after_bytes=b"changed", observations=[])
    except ValueError: pass
    else: raise AssertionError("side-effecting no-work accepted")
    return {"partial_tampered_stale_rejected": 3, "receipt_replay_rejected": True,
            "side_effecting_no_work_rejected": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-file", required=True, type=Path)
    args = parser.parse_args()
    if args.base_file.is_symlink() or not args.base_file.is_file() or args.base_file.stat().st_size > 100000:
        parser.error("bounded regular source file required")
    nat = load_nat(args.base_file)
    with tempfile.TemporaryDirectory(prefix="nat-work-order-") as td:
        root = Path(td)
        results = [test_cli_recovery_and_objective_verification(nat, root),
                   test_false_finish_after_denial(nat, root),
                   test_no_work_and_selection(), test_tampered_partial_stale_and_receipt_replay()]
    packet = {"schema":"nat-work-order-ci-v1", "source_sha256":PINNED, "scenarios":results,
              "live_inference_calls":0, "external_writes":0, "remote_write_authorized":False,
              "limitations":"Synthetic provider; exact installed NAT CLI; local deterministic verifier and temporary workspace; not proof of arbitrary task correctness or hosted publication."}
    print(json.dumps(packet, sort_keys=True))


if __name__ == "__main__":
    main()
