#!/usr/bin/env python3
"""One bounded maintenance cycle. AI can suggest one replacement, never a command."""
import argparse
import difflib
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76"
MAX_SOURCE = 20000
MAX_RESPONSE = 64000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def replacement(source, obj):
    if not isinstance(obj, dict) or set(obj) != {"old", "new", "reason"}:
        raise ValueError("Unexpected proposal schema")
    old, new, reason = (obj[k] for k in ("old", "new", "reason"))
    if not all(isinstance(x, str) for x in (old, new, reason)):
        raise ValueError("Non-string proposal")
    if len(reason.encode()) > 500 or any(not c.isprintable() and c not in "\n\t" for c in reason):
        raise ValueError("Invalid reason")
    if old == new == "":
        return None
    if not old.strip() or len(old.encode()) > 2000 or len(new.encode()) > 3000:
        raise ValueError("Proposal outside bounds")
    if source.count(old) != 1 or old == new or "\x00" in new:
        raise ValueError("Replacement must be unique and nontrivial")
    candidate = source.replace(old, new, 1)
    if len(candidate.encode()) > MAX_SOURCE:
        raise ValueError("Candidate exceeds source budget")
    compile(candidate, "nat.py", "exec")
    return candidate

def content_of(result):
    # The edge supplies only a normalized proposal, never raw provider reasoning.
    if not isinstance(result, dict) or set(result) != {"proposal"}:
        raise ValueError("Invalid review response")
    proposal = result["proposal"]
    if not isinstance(proposal, dict):
        raise ValueError("No structured proposal")
    return proposal

def request_review(source, baseline):
    url = os.environ.get("AUTONOMY_URL", "")
    token = os.environ.get("AUTONOMY_TOKEN", "")
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment or u.path != "/review" or u.port not in (None, 443):
        raise ValueError("Set AUTONOMY_URL to the trusted HTTPS Worker /review endpoint")
    if not (32 <= len(token) <= 512) or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError("Missing or invalid AUTONOMY_TOKEN")
    if len(source.encode()) > MAX_SOURCE:
        raise ValueError("Source exceeds review budget")
    body = json.dumps({"source":source,"baseline_passed":baseline}, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type":"application/json", "Authorization":"Bearer "+token})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=90) as response:
        raw = response.read(MAX_RESPONSE+1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Review response too large")
    return content_of(json.loads(raw))

def test_source(source, smoke):
    """No candidate code executes on the runner host. Only two explicit files are mounted."""
    with tempfile.TemporaryDirectory(prefix="nat-autonomy-") as td:
        root = Path(td)
        root.chmod(0o755)
        for name, text in (("nat.py",source),("smoke.py",smoke)):
            path = root / name
            path.write_text(text, encoding="utf-8")
            path.chmod(0o644)
        name = "nat-audit-"+uuid.uuid4().hex[:16]
        docker = ["docker", "--host=unix:///var/run/docker.sock"]
        args = docker + ["run","--pull=never","--rm","--name",name,"--network=none","--read-only",
                "--cap-drop=ALL","--security-opt=no-new-privileges","--pids-limit=64",
                "--memory=256m","--cpus=1","--user=65534:65534","--log-driver=none",
                "--tmpfs","/tmp:rw,nosuid,nodev,size=32m","-e","HOME=/tmp",
                "-v",f"{root}:/work:ro", "-w","/work",IMAGE,
                "python","-I","-B","/work/smoke.py"]
        # The Docker client need not inherit the inference credential.
        env = {k:v for k,v in os.environ.items() if k in ("PATH","HOME","LANG","LC_ALL")}
        try:
            result = subprocess.run(args,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)
            return result.returncode == 0
        except subprocess.TimeoutExpired:
            return False
        finally:
            subprocess.run(docker + ["rm","-f",name],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)

def report(lines):
    summary = "\n".join(lines)+"\n"
    dest = os.environ.get("GITHUB_STEP_SUMMARY")
    if dest:
        with open(dest,"a",encoding="utf-8") as f:
            f.write(summary)
        print("Maintenance details recorded in the private run summary.")
    else:
        # Do not emit control characters sent in a proposal to the terminal.
        print("".join(c for c in summary if c.isprintable() or c in "\n\t"))

def self_test():
    s = "x = 1\n"
    assert replacement(s,{"old":"1","new":"2","reason":"test"}) == "x = 2\n"
    assert replacement(s,{"old":"","new":"","reason":"none"}) is None
    for obj in ({"old":"missing","new":"2","reason":"bad"}, {"old":"1","new":"!","reason":"bad"},
                {"old":"1","new":"2","reason":"bad","command":"echo nope"}):
        try:
            replacement(s,obj)
        except (ValueError,SyntaxError):
            pass
        else:
            raise AssertionError("Invalid proposal accepted")
    assert content_of({"proposal": {"old":"","new":"","reason":"none"}})["old"] == ""
    for invalid in ({"response":"not normalized"}, {"proposal":None}, {"proposal":{},"raw":"unexpected"}):
        try:
            content_of(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Malformed response accepted")
    print("Policy self-tests passed")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--ai",action="store_true",help="Explicit permission to send nat.py to configured Worker")
    args = p.parse_args()
    if args.self_test:
        self_test()
        return 0
    self_test()
    if not shutil.which("docker"):
        raise SystemExit("Docker required for isolated candidate tests")
    source = (ROOT/"nat.py").read_text(encoding="utf-8")
    smoke = (ROOT/"autonomy/smoke.py").read_text(encoding="utf-8")
    compile(source,"nat.py","exec")
    compile(smoke,"smoke.py","exec")
    baseline = test_source(source,smoke)
    lines = ["# NAT autonomous maintenance","",f"Commit: {os.environ.get('GITHUB_SHA','local')}",
             f"Baseline smoke checks: {'PASS' if baseline else 'FAIL'}",
             "Policy: one proposed replacement, no auto-merge, no deployment, no uploaded artifacts."]
    if not args.ai:
        lines.append("AI disabled; deterministic checks only.")
        report(lines)
        return 0 if baseline else 1
    outcome = 0 if baseline else 1
    try:
        proposal = request_review(source,baseline)
        candidate = replacement(source,proposal)
        if candidate is None:
            lines.append("Reviewer proposed no change.")
        elif test_source(candidate,smoke):
            diff = "".join(difflib.unified_diff(source.splitlines(True),candidate.splitlines(True),
                           fromfile="a/nat.py",tofile="b/nat.py"))
            lines += ["Candidate exited successfully under isolated smoke harness; result is not proof of safety or test integrity. Human review still mandatory.",
                      "<pre>"+html.escape(proposal["reason"])+"</pre>",
                      "<pre>"+html.escape(diff[:16000])+"</pre>"]
        else:
            lines.append("Candidate rejected: isolated smoke checks failed.")
            outcome = 1
    except (ValueError, SyntaxError, OSError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        # Do not print upstream errors, credentials, or response bodies.
        lines.append("AI cycle stopped safely: "+type(exc).__name__+". No automatic retry.")
        outcome = 1
    report(lines)
    return outcome

if __name__ == "__main__":
    raise SystemExit(main())
