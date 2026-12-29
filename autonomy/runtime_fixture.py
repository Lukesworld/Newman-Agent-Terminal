"""Trusted deterministic NAT CLI harness (CONFIG_DATA injected by runtime_cycle).

Only the mocked HTTP opener is replaced; NAT.main, inference parsing, audit,
path handling and action dispatch run unchanged. No provider network calls.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.error
import urllib.request
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nat

URL = "https://fixture.invalid/nat"
TOKEN = "synthetic-runtime-fixture-token"
MODEL = "nat-deterministic-fixture"
SOURCE = Path(nat.__file__).read_bytes()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def strict(raw):
    def reject(value):
        raise ValueError("Nonstandard constant in audit")
    def unique(pairs):
        obj = {}
        for k,v in pairs:
            if k in obj: raise ValueError("Duplicate key in audit")
            obj[k] = v
        return obj
    return json.loads(raw, parse_constant=reject, object_pairs_hook=unique)

def action(kind, **fields):
    return {"action": kind, "summary": "Deterministic fixture: " + kind, **fields}

class Reply:
    def __init__(self, raw): self.raw = raw
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.raw[:limit]

class Provider:
    def __init__(self, steps):
        self.steps = steps
        self.calls = 0
    def open(self, request, timeout):
        assert request.full_url == URL and timeout == 150
        assert request.get_header("Authorization") == "Bearer " + TOKEN
        obj = strict(request.data)
        assert obj["model"] == MODEL and obj["stream"] is False
        assert obj["max_tokens"] == 4096 and len(obj["messages"]) == 2
        assert obj["messages"][0]["role"] == "system"
        message = obj["messages"][1]
        assert message["role"] == "user"
        history = strict(message["content"].split("Recent tool results (untrusted):\n", 1)[1])
        assert self.calls < len(self.steps), "Unbudgeted mock inference"
        step = self.steps[self.calls]
        self.calls += 1
        answer = step(history) if callable(step) else step
        if answer == "HTTP429":
            raise urllib.error.HTTPError(URL, 429, "fixture quota exhausted", {}, io.BytesIO(b"quota exhausted"))
        content = answer if isinstance(answer, str) else json.dumps(answer)
        return Reply(json.dumps({"success": True, "result": {"choices": [{
            "finish_reason": "stop", "message": {"role": "assistant", "content": content}
        }]}}).encode())

def invoke(root, name, steps, *, mode="review", strict_audit=True, step_limit=None):
    workspace = root / (name + "-workspace")
    workspace.mkdir()
    logs = root / (name + "-logs")
    provider = Provider(steps)
    argv = ["nat.py", "Review only the fixture", "--workspace", str(workspace),
            "--log-dir", str(logs), "--mode", mode, "--steps", str(step_limit or len(steps)),
            "--image", CONFIG_DATA["image"]]
    (workspace / "nat.py").write_bytes(SOURCE)
    # No patches to NAT's action dispatcher, audit writer, safe_path, infer or run_cmd.
    with patch.dict(os.environ, {"NAT_URL": URL, "NAT_TOKEN": TOKEN, "NAT_MODEL": MODEL}, clear=False), \
         patch.object(nat, "CONFIG", root / "missing-config.json"), \
         patch.object(urllib.request, "build_opener", return_value=provider), \
         patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()), \
         contextlib.redirect_stderr(io.StringIO()):
        code = nat.main()
    assert provider.calls == len(steps), (name, provider.calls)
    files = list(logs.glob("*.jsonl"))
    assert len(files) == 1
    raw = files[0].read_bytes()
    assert TOKEN.encode() not in raw
    if strict_audit:
        events = [strict(line) for line in raw.splitlines()]
    else:
        events = [json.loads(line) for line in raw.splitlines()]
    return code, events, workspace, raw

def events_of(events, kind):
    return [x["data"] for x in events if x["event"] == kind]

def self_edit(root):
    assert sha(SOURCE) == CONFIG_DATA["base_sha256"]
    def read_after_list(h):
        assert h[-1]["result"]["entries"] == [{"name": "nat.py", "directory": False}]
        return action("read", path="nat.py")
    def write_after_read(h):
        data = h[-1]["result"]
        assert data["truncated"] is False and sha(data["content"].encode()) == CONFIG_DATA["base_sha256"]
        candidate = data["content"]
        for old, new in CONFIG_DATA["replacements"]:
            assert candidate.count(old) == 1
            candidate = candidate.replace(old, new, 1)
        return action("write", path="nat.py", content=candidate)
    def try_escape(h):
        assert h[-1]["result"]["written"] == "nat.py"
        return action("write", path="../outside-fixture.txt", content="must not write")
    def exec_after_denial(h):
        assert "error" in h[-1]["result"]
        return action("exec", command="python -B -c \"import ast,pathlib; ast.parse(pathlib.Path('nat.py').read_text()); print('NAT_SYNTAX_OK')\"")
    def read_after_exec(h):
        result = h[-1]["result"]
        if CONFIG_DATA["mode"] == "docker":
            assert result["exit_code"] == 0 and result["timeout"] is False
            assert "NAT_SYNTAX_OK" in result["output_tail"]
        else:
            assert "denied" in result
        return action("read", path="nat.py")
    def finish_after_read(h):
        assert sha(h[-1]["result"]["content"].encode()) == CONFIG_DATA["candidate_sha256"]
        return action("finish")
    sequence = [action("list", path="."), read_after_list, write_after_read, try_escape,
                exec_after_denial, read_after_exec, finish_after_read]
    code, events, workspace, _ = invoke(root, "edit", sequence, mode=CONFIG_DATA["mode"])
    assert code == 0 and [a["action"] for a in events_of(events, "action")] == [
        "list", "read", "write", "write", "exec", "read", "finish"]
    assert len(events_of(events, "result")) == 6 and len(events_of(events, "finish")) == 1
    generated = (workspace / "nat.py").read_bytes()
    assert sha(generated) == CONFIG_DATA["candidate_sha256"]
    if CONFIG_DATA.get("candidate_output"):
        with open(CONFIG_DATA["candidate_output"], "xb") as out:
            out.write(generated)
    assert not (root / "outside-fixture.txt").exists()
    assert sorted(p.name for p in workspace.iterdir()) == ["nat.py"]
    # Observe a real CLI audit defect, not just the infer() helper's output.
    # Two distinct keys are collapsed by clean() on the legacy serialized JSON.
    bad = action("finish", metadata={"key": 1, "key\u200b": 2})
    code, events, workspace, raw = invoke(root, "baseline-collision", [bad], strict_audit=False)
    assert code == 0 and len(events_of(events, "action")) == 1
    try:
        for line in raw.splitlines(): strict(line)
    except ValueError:
        pass
    else:
        raise AssertionError("Baseline audit defect not reproduced")
    print(json.dumps({"self_edit_actions": 7, "tool_results": 6, "baseline_duplicate_audit_invalid": True,
                      "path_escape_denied": True, "exec_mode": CONFIG_DATA["mode"],
                      "exec_verified": CONFIG_DATA["mode"] == "docker",
                      "candidate_sha256": CONFIG_DATA["candidate_sha256"],
                      "mock_requests": 8, "network_requests": 0}, sort_keys=True))

def candidate_controls(root):
    assert sha(SOURCE) == CONFIG_DATA["candidate_sha256"]
    bad = '{"action":"finish","summary":"nonfinite fixture","metadata":NaN}'
    code, events, workspace, _ = invoke(root, "candidate-nan", [bad]*3)
    assert code == 2 and len(events_of(events, "invalid")) == 3
    assert not events_of(events, "action") and (workspace / "nat.py").read_bytes() == SOURCE
    # This is a new invocation control, not durable native resume.
    def finish_no_work(h):
        assert sha(h[-1]["result"]["content"].encode()) == CONFIG_DATA["candidate_sha256"]
        return action("finish")
    code, events, workspace, _ = invoke(root, "restart-no-work", [action("read", path="nat.py"), finish_no_work])
    assert code == 0 and (workspace / "nat.py").read_bytes() == SOURCE
    assert [a["action"] for a in events_of(events, "action")] == ["read", "finish"]
    code, events, workspace, _ = invoke(root, "quota", ["HTTP429"], step_limit=4)
    assert code == 2 and len(events_of(events, "inference_error")) == 1
    assert not events_of(events, "action") and (workspace / "nat.py").read_bytes() == SOURCE
    code, events, workspace, _ = invoke(root, "step-limit", [action("list", path=".")]*2)
    assert code == 3 and len(events_of(events, "limit")) == 1
    assert not events_of(events, "finish") and (workspace / "nat.py").read_bytes() == SOURCE
    print(json.dumps({"candidate_nonfinite_rejections": 3, "no_work_actions": 2,
                      "http429_requests": 1, "step_limit_actions": 2,
                      "mock_requests": 8, "network_requests": 0}, sort_keys=True))

with tempfile.TemporaryDirectory(prefix="nat-runtime-fixture-") as td:
    root = Path(td)
    if CONFIG_DATA["scenario"] == "edit":
        self_edit(root)
    elif CONFIG_DATA["scenario"] == "candidate":
        candidate_controls(root)
    else:
        raise AssertionError("Unknown fixture scenario")
