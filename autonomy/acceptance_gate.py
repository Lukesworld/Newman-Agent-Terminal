#!/usr/bin/env python3
"""Inert acceptance proof for one reviewed inference-completion repair.

No network, provider credentials, branch API or remote write. The only ref
mutation is an explicitly disposable local Git rehearsal. Do not grant this
lab write credentials or treat a passing proof as general model-code approval.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "Lukesworld/Newman-Agent-Terminal"
TARGET = "refs/heads/autonomous-development"
MAIN = "refs/heads/main"
BASE_COMMIT = "5341cc406a6f4bc37ad56a83b056b9040503142b"
BASE_HASH = "f282076205a2ea193dd6a183f09215b9624e332617e9a9d0fbf1832849469540"
CANDIDATE_HASH = "7a389af80ffae553e06b713099c9a2fed1ab06d50ffda98f90812f1bf84769c7"

OLD_READ = b"            obj = json.loads(r.read(2_000_000))\n"
NEW_READ = (
    b"            raw = r.read(2_000_001)\n"
    b"            if len(raw)>2_000_000: raise ValueError('Inference response too large')\n"
    b"            obj = json.loads(raw)\n"
)
OLD_VALIDATE = (
    b"    obj = obj.get('result',obj)\n"
    b"    content = obj['choices'][0]['message']['content']\n"
)
NEW_VALIDATE = (
    b"    if not isinstance(obj,dict) or obj.get('success') is False or obj.get('error'):\n"
    b"        raise ValueError('Provider rejected inference')\n"
    b"    obj = obj.get('result',obj)\n"
    b"    if not isinstance(obj,dict): raise ValueError('Invalid inference envelope')\n"
    b"    choices = obj.get('choices')\n"
    b"    if not isinstance(choices,list) or len(choices)!=1 or not isinstance(choices[0],dict) or choices[0].get('finish_reason')!='stop':\n"
    b"        raise ValueError('Incomplete inference response')\n"
    b"    message = choices[0].get('message')\n"
    b"    if not isinstance(message,dict) or message.get('role')!='assistant' or message.get('refusal') or message.get('tool_calls') or message.get('function_call'):\n"
    b"        raise ValueError('Unexpected inference message')\n"
    b"    content = message.get('content')\n"
)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def reviewed_sources(base, candidate):
    if not isinstance(base, bytes) or not isinstance(candidate, bytes):
        raise ValueError("Byte-exact reviewed source required")
    if sha(base) != BASE_HASH or sha(candidate) != CANDIDATE_HASH:
        raise ValueError("Unreviewed source")
    if (base.count(OLD_READ) != 1 or base.count(OLD_VALIDATE) != 1 or
            base.replace(OLD_READ, NEW_READ, 1).replace(OLD_VALIDATE, NEW_VALIDATE, 1) != candidate):
        raise ValueError("Unexpected repair diff")

def baseline_fixture(candidate):
    """Reconstruct the public pinned baseline, with byte/hash verification."""
    if not isinstance(candidate, bytes) or sha(candidate) != CANDIDATE_HASH:
        raise ValueError("Unreviewed candidate")
    if candidate.count(NEW_READ) != 1 or candidate.count(NEW_VALIDATE) != 1:
        raise ValueError("Ambiguous inverse patch")
    base = candidate.replace(NEW_READ, OLD_READ, 1).replace(NEW_VALIDATE, OLD_VALIDATE, 1)
    reviewed_sources(base, candidate)
    return base

def _infer_callable(source):
    # Only reached after both full-source pins and the exact diff pass.
    # Run just the three manually reviewed exact fixture definitions. This is
    # not general candidate execution: arbitrary model bytes fail before exec.
    selected = {"clean", "NoRedirect", "infer"}
    tree = ast.parse(source)
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in selected]
    if {n.name for n in nodes} != selected or len(nodes) != 3:
        raise ValueError("Unexpected inference test definitions")
    scope = {"json": json, "re": re, "urllib": urllib}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<reviewed-inference-fixture>", "exec"), scope)
    return scope["infer"]

class _Response:
    def __init__(self, raw):
        self.raw = raw
    def __enter__(self):
        return self
    def __exit__(self, *unused):
        return False
    def read(self, size):
        return self.raw[:size]

class _Opener:
    def __init__(self, raw):
        self.raw = raw
        self.calls = 0
    def open(self, request, timeout):
        self.calls += 1
        if self.calls != 1 or request.full_url != "https://fixture.invalid/review" or timeout != 150:
            raise AssertionError("Unexpected test request")
        return _Response(self.raw)

def _probe(infer, raw):
    opener = _Opener(raw)
    # Real urllib opener never runs; all responses are fixed synthetic bytes.
    with patch.object(urllib.request, "build_opener", return_value=opener):
        try:
            result = infer("https://fixture.invalid/review", "synthetic-not-a-secret", "fixture", [])
        finally:
            if opener.calls != 1:
                raise AssertionError("Expected exactly one mocked request")
    return result

def prove_patch(base, candidate):
    reviewed_sources(base, candidate)
    old, new = _infer_callable(base), _infer_callable(candidate)
    expected = {"action": "finish", "summary": "fixture"}
    def envelope(reason="stop", **fields):
        return {"choices": [{"finish_reason": reason, "message": {
            "role": "assistant", "content": json.dumps(expected), **fields}}]}
    def wire(obj):
        return json.dumps(obj).encode()
    # Concrete independently reproduced defects: a syntactically valid
    # truncated response, and a valid response exceeding the size cap.
    valid = wire(envelope())
    oversized = valid + b" " * (2_000_001 - len(valid))
    if _probe(old, wire(envelope("length"))) != expected or _probe(old, oversized) != expected:
        raise ValueError("Baseline defect not reproduced")
    for raw in (valid, wire({"success": True, "result": envelope()})):
        if _probe(new, raw) != expected:
            raise ValueError("Valid response regression")
    invalid = (
        wire(envelope("length")), oversized, wire(envelope(role="user")),
        wire(envelope(refusal="no")), wire(envelope(tool_calls=[{}])),
        wire(envelope(function_call={"name": "fixture"})),
        wire({"success": False, "result": envelope()}),
        wire({"error": "fixture", **envelope()}),
        wire({"choices": envelope()["choices"] * 2}),
        wire({"choices": []}), wire({"result": []}), wire([]),
        wire(envelope(content=None)),
    )
    for raw in invalid:
        try:
            _probe(new, raw)
        except ValueError:
            continue
        raise ValueError("Reviewed candidate accepted invalid inference")
    return {"baseline_defects_reproduced": 2, "valid_responses": 2, "invalid_rejected": len(invalid)}

def _plan(*, repository, target_ref, target_head, main_head, expected_base,
          base, candidate, changed_paths, stop_requested):
    """Pure guard. No caller-supplied expected head in the production entry."""
    if stop_requested is not False:
        raise ValueError("Stop requested or unknown")
    if repository != REPOSITORY or target_ref != TARGET:
        raise ValueError("Repository or fixed target mismatch")
    if not re.fullmatch(r"[0-9a-f]{40}", expected_base):
        raise ValueError("Invalid expected head")
    if target_head != expected_base or main_head != expected_base:
        raise ValueError("Stale development or protected main head")
    if tuple(changed_paths) != ("nat.py",):
        raise ValueError("Only nat.py may change")
    evidence = prove_patch(base, candidate)
    return {"status": "inert-plan", "repository": REPOSITORY, "target_ref": TARGET,
            "expected_head": expected_base, "protected_main": main_head,
            "changed_paths": ["nat.py"], "base_sha256": BASE_HASH,
            "candidate_sha256": CANDIDATE_HASH, "regression": evidence,
            "remote_write_authorized": False}

def plan_fixed_branch(*, repository, target_ref, target_head, main_head, base,
                      candidate, changed_paths, stop_requested=True):
    """The reviewed real-branch plan is pinned to a trusted immutable commit."""
    return _plan(repository=repository, target_ref=target_ref, target_head=target_head,
                 main_head=main_head, expected_base=BASE_COMMIT, base=base,
                 candidate=candidate, changed_paths=changed_paths,
                 stop_requested=stop_requested)

def rehearse(candidate):
    """Real local Git lease/branch isolation, in a disposable no-remote repo."""
    base = baseline_fixture(candidate)
    with tempfile.TemporaryDirectory(prefix="nat-acceptance-rehearsal-") as tmp:
        root = Path(tmp)
        repo = root / "repo"
        repo.mkdir()
        template = root / "empty-template"
        template.mkdir()
        env = {
            "PATH": os.environ["PATH"], "HOME": str(root),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_AUTHOR_NAME": "NAT fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "NAT fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            "LC_ALL": "C",
        }
        def git(*args, check=True, input=None):
            return subprocess.run(["git", *args], cwd=repo, env=env, input=input,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check, timeout=15)
        def out(*args):
            return git(*args).stdout.decode().strip()
        git("init", "--initial-branch=main", "--template="+str(template))
        if out("remote") != "":
            raise ValueError("Unexpected remote")
        (repo / "nat.py").write_bytes(base)
        (repo / "trusted-policy.txt").write_text("do not change\n")
        git("add", "--", "nat.py", "trusted-policy.txt")
        old = out("commit-tree", out("write-tree"), "-m", "fixture baseline")
        git("update-ref", "--no-deref", MAIN, old)
        git("update-ref", "--no-deref", TARGET, old)
        # Stage only the exact reviewed candidate in the disposable index.
        (repo / "nat.py").write_bytes(candidate)
        git("add", "--", "nat.py")
        new = out("commit-tree", out("write-tree"), "-p", old, "-m", "fixture reviewed repair")
        paths = out("diff-tree", "--no-commit-id", "--name-only", "-r", old, new).splitlines()
        plan = _plan(repository=REPOSITORY, target_ref=TARGET, expected_base=old,
            target_head=out("rev-parse", TARGET), main_head=out("rev-parse", MAIN),
            base=git("show", old+":nat.py").stdout, candidate=git("show", new+":nat.py").stdout,
            changed_paths=paths, stop_requested=False)
        if out("rev-parse", new+"^") != old:
            raise ValueError("Candidate is not a one-parent fast-forward")
        git("update-ref", "--no-deref", TARGET, new, old)
        if out("rev-parse", MAIN) != old or out("rev-parse", TARGET) != new:
            raise ValueError("Branch isolation failed")
        if git("show", MAIN+":nat.py").stdout != base or git("show", TARGET+":nat.py").stdout != candidate:
            raise ValueError("Branch content isolation failed")
        if git("show", MAIN+":trusted-policy.txt").stdout != git("show", TARGET+":trusted-policy.txt").stdout:
            raise ValueError("Trusted file changed")
        stale = git("update-ref", "--no-deref", TARGET, old, old, check=False)
        if stale.returncode == 0 or out("rev-parse", TARGET) != new:
            raise ValueError("Stale lease was not rejected")
        if out("remote") != "":
            raise ValueError("Unexpected remote")
        return {"status": "local-rehearsal", "regression": plan["regression"],
                "changed_paths": paths, "main_unchanged": True,
                "development_fast_forward": True, "stale_lease_rejected": True,
                "remote_write_authorized": False, "remote_count": 0}

def docker_proof(candidate):
    """Independent isolated fixture: baseline control pass, both defects reproduced, repair pass."""
    base = baseline_fixture(candidate)
    # The entire pinned file is run only as an import inside the existing
    # credential-free, no-network Docker harness, never arbitrary model code.
    from run import test_source
    fixture = r'''
import json
import pathlib
import sys
import urllib.request
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nat

EXPECTED = {"action": "finish", "summary": "fixture"}

def wire(reason):
    return json.dumps({"choices": [{"finish_reason": reason, "message": {
        "role": "assistant", "content": json.dumps(EXPECTED)}}]}).encode()

class Reply:
    def __init__(self, raw): self.raw = raw
    def __enter__(self): return self
    def __exit__(self, *unused): return False
    def read(self, size): return self.raw[:size]

class Opener:
    def __init__(self, raw): self.raw = raw
    def open(self, request, timeout):
        assert request.full_url == "https://fixture.invalid/review"
        return Reply(self.raw)

def invoke(raw):
    with patch.object(urllib.request, "build_opener", return_value=Opener(raw)):
        return nat.infer("https://fixture.invalid/review", "synthetic-not-a-secret", "fixture", [])

valid = wire("stop")
assert invoke(valid) == EXPECTED, "positive control failed"
'''
    reproduction = fixture + r'''
for bad in (wire("length"), valid + b" " * (2_000_001 - len(valid))):
    assert invoke(bad) == EXPECTED, "Pinned baseline defect not reproduced"
'''
    regression = fixture + r'''
for bad in (wire("length"), valid + b" " * (2_000_001 - len(valid))):
    try:
        invoke(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid inference accepted")
'''
    if not test_source(base.decode("utf-8"), fixture):
        raise ValueError("Isolated baseline positive control failed")
    # Require a successful explicit assertion of both defects; a timeout,
    # runner failure or other nonzero exit is never evidence of reproduction.
    if not test_source(base.decode("utf-8"), reproduction):
        raise ValueError("Isolated baseline defect proof failed")
    if not test_source(candidate.decode("utf-8"), regression):
        raise ValueError("Isolated candidate regression failed")
    return {"status": "isolated-docker-probe", "baseline_control": "pass",
            "baseline_regression": "reproduced-both", "candidate_regression": "pass",
            "remote_write_authorized": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--rehearse", action="store_true")
    mode.add_argument("--docker-proof", action="store_true")
    args = parser.parse_args()
    try:
        candidate = (ROOT / "nat.py").read_bytes()
        proof = rehearse(candidate) if args.rehearse else docker_proof(candidate)
        print(json.dumps(proof, sort_keys=True))
        return 0
    except Exception as exc:
        print("Acceptance proof stopped safely:", type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
