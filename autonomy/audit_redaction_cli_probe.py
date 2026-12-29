"""Actual NAT CLI audit invariants with deterministic, fake provider transport."""
import contextlib
import io
import json
import math
import os
from pathlib import Path
import runpy
import sys
import tempfile
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
URL = "https://fixture.invalid/review"
LONG_TOKEN = "synthetic-audit-not-a-secret"

def wire(action):
    return json.dumps({"choices":[{"finish_reason":"stop","message":{"role":"assistant",
        "content":json.dumps(action,ensure_ascii=True)}}]}).encode()

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise ValueError("duplicate audit key")
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError("nonstandard audit constant")

def finite(value):
    result = float(value)
    if not math.isfinite(result): raise ValueError("audit overflow")
    return result

def strict(line):
    return json.loads(line,object_pairs_hook=unique,parse_constant=reject_constant,parse_float=finite)

def secret_in(value,token):
    pending=[value]
    while pending:
        item=pending.pop()
        if isinstance(item,str) and token in item: return True
        if isinstance(item,list): pending.extend(item)
        if isinstance(item,dict): pending.extend(item); pending.extend(item.values())
    return False

class Reply:
    def __init__(self,raw): self.raw=raw
    def __enter__(self): return self
    def __exit__(self,*unused): return False
    def read(self,size): return self.raw[:size]

class Opener:
    def __init__(self,raw,token): self.raw=raw; self.token=token; self.calls=0
    def open(self,req,timeout):
        self.calls += 1
        assert self.calls == 1 and req.full_url == URL and timeout == 150
        assert req.get_header("Authorization") == "Bearer "+self.token
        return Reply(self.raw)

def real_cli(action, token):
    with tempfile.TemporaryDirectory(prefix="nat-audit-proof-") as td:
        root=Path(td)
        env={"HOME":str(root/"home"),"NAT_URL":URL,"NAT_TOKEN":token,"NAT_MODEL":"fixture"}
        argv=[str(ROOT/"nat.py"),"objective "+token,"--steps","1","--workspace",str(root/"work"),
              "--log-dir",str(root/"audit")]
        opener=Opener(wire(action),token)
        stdout,stderr=io.StringIO(),io.StringIO()
        with patch.object(sys,"argv",argv), patch.dict(os.environ,env,clear=True), \
             patch.object(urllib.request,"build_opener",return_value=opener), \
             contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
            try: runpy.run_path(str(ROOT/"nat.py"),run_name="__main__")
            except SystemExit as err: code=err.code
            else: raise AssertionError("NAT __main__ did not exit")
        assert code==0 and opener.calls==1 and not list((root/"work").iterdir())
        logs=list((root/"audit").glob("*.jsonl"))
        assert len(logs)==1
        lines=logs[0].read_text().splitlines()
        assert len(lines)==3
        try: events=[strict(line) for line in lines]
        except ValueError: return "invalid", None
        assert [event["event"] for event in events]==["start","action","finish"]
        if any(secret_in(event["data"],token) for event in events):
            return "credential-in-payload", events[1]["data"]
        return "valid",events[1]["data"]

def action(metadata,summary="fixture"):
    return {"action":"finish","summary":summary,"metadata":metadata}

def deep():
    a=0
    for _ in range(200): a=[a]
    return a

def verify_unchanged(actual, expected):
    assert actual == expected, "audit changed nonsecret payload"

def verify_collision(actual, metadata, token):
    assert actual["action"] == "finish" and not secret_in(actual, token)
    values=actual["metadata"]
    assert len(values)==len(metadata), "redacted key collision lost fields"
    assert sorted(values.values())==sorted(metadata.values())
    for key,value in metadata.items():
        if token not in key: assert values[key]==value

def verify_secret(actual,meta,token):
    assert actual["action"]=="finish" and not secret_in(actual,token)
    assert actual["metadata"]["ordinary"]==meta["ordinary"]

FIXTURES=(
    ("plain_control", LONG_TOKEN, {"x":1,"list":[True,None,1.5]}, "valid","unchanged"),
    ("printable_unicode", LONG_TOKEN, {"é":"漢字","emoji":"🙂"}, "valid","unchanged"),
    ("escaped_control_keys", LONG_TOKEN, {"x\n":1,"x\t":2}, "valid","unchanged"),
    ("depth_200", LONG_TOKEN, {"deep":deep()}, "valid","unchanged"),
    ("zero_width_key_collision", LONG_TOKEN, {"x":1,"x\u200b":2}, "invalid","unchanged"),
    ("surrogate_key_collision", LONG_TOKEN, {"x":1,"x\ud800":2}, "invalid","unchanged"),
    ("invisible_unique_key", LONG_TOKEN, {"x\u200b":1}, "valid","changed"),
    ("surrogate_value_roundtrip", LONG_TOKEN, {"x":"hello\ud800world"}, "valid","changed"),
    ("quote_backslash_credential", 'synthetic-"quoted"\\path', {"ordinary":1,"value":'pre synthetic-"quoted"\\path post'}, "credential-in-payload","secret"),
    ("colon_structural_credential", ":", {"ordinary":1,"value":"ratio:1"}, "invalid","secret"),
    ("quote_structural_credential", '"', {"ordinary":1,"value":'quoted"string'}, "invalid","secret"),
    ("marker_credential", "[REDACTED]", {"ordinary":1,"value":"[REDACTED]"}, "credential-in-payload","secret"),
    ("redacted_key_collision", LONG_TOKEN, {LONG_TOKEN:1,"[REDACTED]":2,"prefix-"+LONG_TOKEN:3,
         "prefix-[REDACTED]":4,"[REDACTED]#1":5}, "invalid","collision"),
    ("collision_marker_separator", "#", {"#":1,"[REDACTED]":2,"[REDACTED]~1":3}, "invalid","collision"),
)

def main():
    observations={}
    for name, token, metadata, before, mode in FIXTURES:
        # "fixture" is unaffected by all fixture tokens, while start includes the
        # fake credential explicitly; secret fixtures additionally use the summary.
        summary = "fixture " + token if mode=="secret" else "fixture"
        submitted = action(metadata,summary)
        status,actual=real_cli(submitted,token)
        expected="valid" if FIXED else before
        assert status == expected,(name,status,expected)
        if FIXED:
            if mode in ("unchanged","changed"): verify_unchanged(actual,submitted)
            elif mode=="collision": verify_collision(actual,metadata,token)
            else: verify_secret(actual,metadata,token)
        elif status=="valid":
            if mode=="unchanged": verify_unchanged(actual,submitted)
            if mode=="changed": assert actual!=submitted,"baseline unexpectedly preserved payload"
        observations[name] = "preserved" if FIXED or (status=="valid" and mode=="unchanged") else (
            "changed" if status=="valid" else status)
        print("CASE",name,status,"PASS")
    broken=sum(v not in ("preserved",) for v in observations.values())
    print(json.dumps({"fixed":FIXED,"cases":len(FIXTURES),"broken":broken,
        "invalid_json":sum(v=="invalid" for v in observations.values()),
        "credential_exposures":sum(v=="credential-in-payload" for v in observations.values()),
        "silent_payload_changes":sum(v=="changed" for v in observations.values())},sort_keys=True))
if __name__=="__main__": main()
