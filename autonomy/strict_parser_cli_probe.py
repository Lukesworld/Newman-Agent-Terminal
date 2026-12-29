"""Independent real nat.main parser assertions.

Prepend EXPECT_FULL = False for exact development baseline, True for full strict
parser candidate.  Compatible with run.test_source(source, harness).
No provider network, executable commands, filesystem changes outside temp root.
"""
import contextlib
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import urllib.request
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nat

URL = "https://fixture.invalid/nat"
TOKEN = "synthetic-parser-probe-not-a-credential"
ACTION = {"action":"finish","summary":"fixture"}
def outer(text, reason="stop"):
    return json.dumps({"choices":[{"finish_reason":reason,
        "message":{"role":"assistant","content":text}}]}).encode()

valid = outer(json.dumps(ACTION))
text = valid.decode()
def wrapped(success, raw=valid):
    return b'{"success":' + success.encode() + b',"result":' + raw + b'}'
def metadata(number):
    return outer('{"action":"finish","summary":"fixture","metadata":{"value":'+number+'}}')

CASES = {
    "inner_nan": metadata("NaN"),
    "inner_positive_infinity": metadata("Infinity"),
    "inner_negative_infinity": metadata("-Infinity"),
    "inner_positive_overflow": metadata("1e999"),
    "inner_negative_overflow": metadata("-1e999"),
    "outer_duplicate_completion": text.replace('"finish_reason": "stop"', '"finish_reason": "length", "finish_reason": "stop"').encode(),
    "outer_duplicate_role": text.replace('"role": "assistant"', '"role": "user", "role": "assistant"').encode(),
    "outer_duplicate_success": b'{"success":false,"success":true,"result":'+valid+b'}',
    "outer_nan_success": wrapped("NaN"),
    "outer_infinity_usage": b'{"usage":Infinity,"result":'+valid+b'}',
    "outer_negative_infinity_usage": b'{"usage":-Infinity,"result":'+valid+b'}',
    "outer_overflow_usage": b'{"usage":1e999,"result":'+valid+b'}',
    "outer_duplicate_usage": b'{"usage":0,"usage":1,"result":'+valid+b'}',
    "outer_numeric_success": wrapped("1"),
    "outer_string_success": wrapped('"true"'),
}
INVALID_AUDIT = {name for name in CASES if name.startswith("inner_")}
NESTED = {**ACTION, "metadata": {"value": 1.25, "nested":[{"zero":0,"bool":True},None, "str"]}}
CONTROLS = (("direct", valid, ACTION),
            ("wrapped", wrapped("true"), ACTION),
            ("nested_finite", outer(json.dumps(NESTED)), NESTED))
GUARDS = {
    "invalid_completion": outer(json.dumps(ACTION), "length"),
    "oversized_response": valid + b" " * (2_000_001-len(valid)),
    "duplicate_inner_action": outer('{"action":"list","action":"finish","summary":"fixture"}'),
    "duplicate_inner_nested": outer('{"action":"finish","summary":"fixture","metadata":{"x":0,"x":1}}'),
}
class Response:
    def __init__(self, raw): self.raw = raw
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.raw[:limit]
class Provider:
    def __init__(self, raw): self.raw = raw; self.calls = 0
    def open(self, request, timeout):
        assert request.full_url == URL and timeout == 150
        assert request.get_header("Authorization") == "Bearer " + TOKEN
        assert self.calls < 3
        self.calls += 1
        return Response(self.raw)
def strict(raw):
    def reject(value): raise ValueError(value)
    def finite(value):
        result = float(value)
        if not math.isfinite(result): raise ValueError(value)
        return result
    return json.loads(raw, parse_constant=reject, parse_float=finite)

def run(root, name, raw, *, rejected, strict_audit, expected=None):
    workspace = root / (name + "-work")
    logs = root / (name + "-logs")
    provider = Provider(raw)
    args = ["nat.py","Parser fixture","--steps","3","--workspace",str(workspace),
            "--log-dir",str(logs),"--mode","review"]
    with patch.dict(os.environ, {"NAT_URL":URL,"NAT_TOKEN":TOKEN,"NAT_MODEL":"fixture"}), \
         patch.object(nat, "CONFIG", root / "missing-config"), \
         patch.object(urllib.request, "build_opener", return_value=provider), \
         patch.object(sys, "argv", args), \
         contextlib.redirect_stdout(io.StringIO()), \
         contextlib.redirect_stderr(io.StringIO()):
        code = nat.main()
    files = list(logs.glob("*.jsonl"))
    assert len(files)==1 and not list(workspace.iterdir()), name
    audit = files[0].read_bytes()
    assert TOKEN.encode() not in audit, name
    events = [json.loads(line) for line in audit.splitlines()]
    kinds = [e["event"] for e in events]
    if rejected:
        assert (code,provider.calls,kinds)==(2,3,["start","invalid","invalid","invalid"]), (name,code,provider.calls,kinds)
    else:
        assert (code,provider.calls,kinds)==(0,1,["start","action","finish"]), (name,code,provider.calls,kinds)
        action = events[1]["data"]
        assert action["action"]=="finish" and action["summary"]=="fixture", name
        if expected is not None: assert action == expected, name
        if name in INVALID_AUDIT:
            value=action["metadata"]["value"]
            assert type(value) is float and not math.isfinite(value), name
            assert math.isnan(value) if name=="inner_nan" else value == (-math.inf if "negative" in name else math.inf), name
    try:
        parsed = [strict(line) for line in audit.splitlines()]
        assert len(parsed)==len(events), name
        audit_valid=True
    except ValueError:
        audit_valid=False
    assert audit_valid is strict_audit, (name,audit_valid,strict_audit)
    return {"case":name,"exit":code,"calls":provider.calls,"strict_audit":audit_valid}

with tempfile.TemporaryDirectory(prefix="nat-full-parser-probe-") as td:
    root = Path(td)
    results=[]
    for name, raw, expected in CONTROLS:
        results.append(run(root,name,raw,rejected=False,strict_audit=True,expected=expected))
    for name, raw in GUARDS.items():
        results.append(run(root,name,raw,rejected=True,strict_audit=True))
    for name, raw in CASES.items():
        results.append(run(root,name,raw,rejected=EXPECT_FULL,
                    strict_audit=EXPECT_FULL or name not in INVALID_AUDIT))
    print(json.dumps({"full_candidate":EXPECT_FULL,"cases":results,
        "valid_controls":len(CONTROLS),"inherited_guards":len(GUARDS),"malformed_cases":len(CASES),
        "strict_audits":sum(x["strict_audit"] for x in results),"network_requests":0},allow_nan=False,sort_keys=True))
