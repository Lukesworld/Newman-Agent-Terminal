#!/usr/bin/env python3
"""Trusted recipe-only acceptance evidence. No inference or branch writes.

A receipt binds a known source transition to independently tested behavior.
It is NOT an authorization/signature. A separate trusted publisher must
verify the actual successful CI run, current refs and receipt before a CAS.
"""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from types import MappingProxyType

from acceptance_gate import (
    OLD_READ, NEW_READ, OLD_VALIDATE, NEW_VALIDATE,
    BASE_HASH as ORIGINAL_HASH, CANDIDATE_HASH as FIRST_HASH,
)
from run import test_source

REPOSITORY = "Lukesworld/Newman-Agent-Terminal"
TARGET_REF = "refs/heads/autonomous-development"
LAB_REF = "refs/heads/nat-controller-lab-v2"
PROTECTED_MAIN = "5341cc406a6f4bc37ad56a83b056b9040503142b"
FIRST_DEVELOPMENT = "c98f5f6c35aa0638b39ec2744228bc739babe0c6"
MAX_SOURCE = 20_000
MAX_PATCH = 4096
SCHEMA = "nat-publication-evidence-v1"

DUP_OLD = b"    out = json.loads(content)\n"
DUP_NEW = (
    b"    def unique_object(pairs):\n"
    b"        obj = {}\n"
    b"        for key, value in pairs:\n"
    b"            if key in obj: raise ValueError('Duplicate JSON key in model action')\n"
    b"            obj[key] = value\n"
    b"        return obj\n"
    b"    out = json.loads(content, object_pairs_hook=unique_object)\n"
)
SECOND_HASH = "bd4f5d00e7ce7ce8e0c6d0f5f7579f9196b7551228083920a0033595b6566bb8"

SECOND_DEVELOPMENT = "f2bddf1ada47a0ceee89750ed224d331e3551ad1"
THIRD_HASH = "097ee2c43258a0683f9d90199fde9bde310a11bcba14e34f61dba94ed376d163"
CONSTANT_OLD = b"    out = json.loads(content, object_pairs_hook=unique_object)\n"
CONSTANT_NEW = b"    def reject_constant(value):\n        raise ValueError('Nonstandard JSON constant in model action')\n    out = json.loads(content, object_pairs_hook=unique_object, parse_constant=reject_constant)\n"

# Full strict-envelope repair supersedes the historical constants-only recipe.
STRICT_HASH = 'dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6'
STRICT_DEVELOPMENT = "a44de7d24a50e18432c4e36609793d5cb40af102"
AUDIT_HASH = "b5079ca25cea98a656ace1aad577b5875df658958469206dc036ab9659448ebe"
AUDIT_REPLACEMENTS = ((b"    def redact(s): return clean(s).replace(token,'[REDACTED]')\n    def emit(kind, payload):\n        line=redact(json.dumps({'time':datetime.datetime.now(datetime.timezone.utc).isoformat(),'event':kind,'data':payload},ensure_ascii=False))\n", b"    marker = '[REDACTED]' if token not in '[REDACTED]' else ''\n    def redact_text(value):\n        result = value.replace(token, marker)\n        return marker if token in result else result\n    def redact(s): return redact_text(clean(redact_text(str(s))))\n    def audit_data(value):\n        # Traverse iteratively: redaction must not add a recursion limit to\n        # already parsed JSON (or turn a valid deep record into a crash).\n        root = [None]\n        pending = [(root, 0, value)]\n        while pending:\n            parent, key, item = pending.pop()\n            if isinstance(item,str): parent[key] = redact_text(item)\n            elif isinstance(item,list):\n                result = [None] * len(item)\n                parent[key] = result\n                pending.extend((result,i,value) for i,value in enumerate(item))\n            elif isinstance(item,dict):\n                # Reserve every unchanged name before replacing secret-bearing\n                # names. Generate distinct labels if substitutions collide.\n                reserved = {name for name in item if token not in name}\n                result = {}\n                parent[key] = result\n                counter = 0\n                for name,value in item.items():\n                    label = redact_text(name)\n                    if label in result or (label in reserved and label != name):\n                        while True:\n                            counter += 1\n                            label = marker + '#' + str(counter)\n                            if token in label: label = marker + '~' + str(counter)\n                            if token not in label and label not in reserved and label not in result:\n                                break\n                    result[label] = None\n                    pending.append((result,label,value))\n            else: parent[key] = item\n        return root[0]\n    def emit(kind, payload):\n        line=json.dumps({'time':datetime.datetime.now(datetime.timezone.utc).isoformat(),'event':kind,'data':audit_data(payload)},ensure_ascii=True,allow_nan=False)\n"),)
STRICT_REPLACEMENTS = ((b"    try:\n        with urllib.request.build_opener(NoRedirect()).open(req,timeout=150) as r:\n            raw = r.read(2_000_001)\n            if len(raw)>2_000_000: raise ValueError('Inference response too large')\n            obj = json.loads(raw)\n    except urllib.error.HTTPError as e:\n        raise RuntimeError(f'Inference HTTP {e.code}: '+clean(e.read(600).decode(errors='replace')).replace(token,'[REDACTED]')) from None\n    if not isinstance(obj,dict) or obj.get('success') is False or obj.get('error'):\n", b"    import math\n    def unique_object(pairs):\n        obj = {}\n        for key, value in pairs:\n            if key in obj: raise ValueError('Duplicate JSON key in inference response')\n            obj[key] = value\n        return obj\n    def reject_constant(_):\n        raise ValueError('Nonstandard JSON constant in inference response')\n    def finite_float(number):\n        value = float(number)\n        if not math.isfinite(value): raise ValueError('Nonfinite JSON number in inference response')\n        return value\n    def strict_json(raw):\n        return json.loads(raw, object_pairs_hook=unique_object,\n                          parse_constant=reject_constant, parse_float=finite_float)\n    try:\n        with urllib.request.build_opener(NoRedirect()).open(req,timeout=150) as r:\n            raw = r.read(2_000_001)\n            if len(raw)>2_000_000: raise ValueError('Inference response too large')\n            obj = strict_json(raw)\n    except urllib.error.HTTPError as e:\n        raise RuntimeError(f'Inference HTTP {e.code}: '+clean(e.read(600).decode(errors='replace')).replace(token,'[REDACTED]')) from None\n    if not isinstance(obj,dict) or ('success' in obj and obj['success'] is not True) or obj.get('error'):\n"), (b"    def unique_object(pairs):\n        obj = {}\n        for key, value in pairs:\n            if key in obj: raise ValueError('Duplicate JSON key in model action')\n            obj[key] = value\n        return obj\n    out = json.loads(content, object_pairs_hook=unique_object)\n", b'    out = strict_json(content)\n'))

@dataclass(frozen=True)
class Recipe:
    recipe_id: str
    base_commit: str
    base_sha256: str
    candidate_sha256: str
    replacements: tuple
    probe: str

REGISTRY = MappingProxyType({
    "inference-completion-v1": Recipe(
        "inference-completion-v1", PROTECTED_MAIN, ORIGINAL_HASH, FIRST_HASH,
        ((OLD_READ, NEW_READ), (OLD_VALIDATE, NEW_VALIDATE)), "completion"),
    "reject-duplicate-json-v1": Recipe(
        "reject-duplicate-json-v1", FIRST_DEVELOPMENT, FIRST_HASH, SECOND_HASH,
        ((DUP_OLD, DUP_NEW),), "duplicates"),
    "reject-json-constants-v1": Recipe(
        "reject-json-constants-v1", SECOND_DEVELOPMENT, SECOND_HASH, THIRD_HASH,
        ((CONSTANT_OLD, CONSTANT_NEW),), "constants"),
    "strict-json-envelope-v1": Recipe(
        "strict-json-envelope-v1", SECOND_DEVELOPMENT, SECOND_HASH, STRICT_HASH,
        STRICT_REPLACEMENTS, "strict-json"),
    "audit-structural-redaction-v1": Recipe(
        "audit-structural-redaction-v1", STRICT_DEVELOPMENT, STRICT_HASH, AUDIT_HASH,
        AUDIT_REPLACEMENTS, "audit-redaction"),
})

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(packet):
    return json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def select_recipe(base, recipe_id=None):
    if type(base) is not bytes or not 0 < len(base) <= MAX_SOURCE:
        raise ValueError("Bounded byte-exact source required")
    found = [r for r in REGISTRY.values() if r.base_sha256 == sha(base)
             and (r.recipe_id != "reject-json-constants-v1" if recipe_id is None else r.recipe_id == recipe_id)]
    if len(found) != 1:
        raise ValueError("No unique reviewed recipe for this source")
    return found[0]

def derive(base, recipe_id=None):
    """Pure deterministic byte transformation; never import/execute candidate."""
    recipe = select_recipe(base, recipe_id)
    changes = recipe.replacements
    if not 0 < len(changes) <= 2 or sum(len(a)+len(b) for a,b in changes) > MAX_PATCH:
        raise ValueError("Patch outside reviewed bounds")
    result = base
    for old, new in changes:
        if not old or old == new or result.count(old) != 1:
            raise ValueError("Nonunique or redundant replacement")
        result = result.replace(old, new, 1)
    if len(result) > MAX_SOURCE or result == base or sha(result) != recipe.candidate_sha256:
        raise ValueError("Candidate bytes differ from reviewed recipe")
    compile(result, "nat.py", "exec")  # syntax only, not execution
    return result

# This harness is trusted fixed source. The exact frozen application files
# are imported only inside run.test_source's no-network restricted container.
COMMON = r'''
import json
import pathlib
import sys
import urllib.request
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nat

EXPECTED = {"action":"finish","summary":"fixture"}
CONTROL = {"action":"finish","summary":"fixture","metadata":{"x":1}}

def wire(content, reason="stop", wrapped=False):
    obj = {"choices":[{"finish_reason":reason,"message":{"role":"assistant","content":content}}]}
    return json.dumps({"success":True,"result":obj} if wrapped else obj).encode()

class Reply:
    def __init__(self, raw): self.raw = raw
    def __enter__(self): return self
    def __exit__(self, *unused): return False
    def read(self, size): return self.raw[:size]

class Opener:
    def __init__(self, raw): self.raw = raw; self.calls = 0
    def open(self, request, timeout):
        self.calls += 1
        if self.calls != 1 or request.full_url != "https://fixture.invalid/review" or timeout != 150:
            raise AssertionError("unexpected fixture request")
        return Reply(self.raw)

def invoke(raw):
    opener = Opener(raw)
    with patch.object(urllib.request, "build_opener", return_value=opener):
        try:
            return nat.infer("https://fixture.invalid/review", "synthetic-not-a-secret", "fixture", [])
        finally:
            if opener.calls != 1: raise AssertionError("expected one mocked request")

valid = wire(json.dumps(EXPECTED))
assert invoke(valid) == EXPECTED, "valid response control failed"
assert invoke(wire(json.dumps(CONTROL), wrapped=True)) == CONTROL, "wrapped nested control failed"
'''
PROBES = MappingProxyType({
    "completion": r'''
cases = [
    (wire(json.dumps(EXPECTED), reason="length"), EXPECTED),
    (valid+b" "*(2_000_001-len(valid)), EXPECTED),
]
''',
    "duplicates": r'''
# Preserve the first independently repaired invalid-completion and size guards.
for inherited in (wire(json.dumps(EXPECTED), reason="length"),
                  valid+b" "*(2_000_001-len(valid))):
    try:
        invoke(inherited)
    except ValueError:
        pass
    else:
        raise AssertionError("inherited inference guard regressed")
cases = [
    (wire('{"action":"list","action":"finish","summary":"fixture"}'), EXPECTED),
    (wire('{"action":"finish","summary":"fixture","metadata":{"x":0,"x":1}}'), CONTROL),
]
''',
    "constants": r'''
# Verify all earlier guards continue to reject invalid replies.
for inherited in (wire(json.dumps(EXPECTED), reason="length"),
                  valid+b" "*(2_000_001-len(valid)),
                  wire('{"action":"list","action":"finish","summary":"fixture"}'),
                  wire('{"action":"finish","summary":"fixture","metadata":{"x":0,"x":1}}')):
    try:
        invoke(inherited)
    except ValueError:
        pass
    else:
        raise AssertionError("inherited inference guard regressed")
cases = [
    (wire('{"action":"finish","summary":"fixture","metadata":Infinity}'),
     {**EXPECTED, "metadata":float("inf")}),
    (wire('{"action":"finish","summary":"fixture","metadata":-Infinity}'),
     {**EXPECTED, "metadata":float("-inf")}),
]
''',
})
EXPECT_BASELINE = r'''
for raw, expected in cases:
    # Positive proof of the actual defect, not any process failure.
    assert invoke(raw) == expected, "baseline defect not reproduced"
'''
EXPECT_CANDIDATE = r'''
for raw, expected in cases:
    try:
        invoke(raw)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid inference was accepted")
'''

def harnesses(recipe):
    if recipe.probe == "audit-redaction":
        # Both actual strict-parser source versions must preserve all its guards.
        inherited = "EXPECT_FULL = True\n" + Path(__file__).with_name(
            "strict_parser_cli_probe.py").read_text(encoding="utf-8")
        audit = Path(__file__).with_name("audit_redaction_cli_probe.py").read_text(encoding="utf-8")
        return (inherited + "\nFIXED = False\n" + audit, inherited + "\nFIXED = True\n" + audit)
    if recipe.probe == "strict-json":
        probe = Path(__file__).with_name("strict_parser_cli_probe.py").read_text(encoding="utf-8")
        return "EXPECT_FULL = False\n" + probe, "EXPECT_FULL = True\n" + probe
    common = COMMON + PROBES[recipe.probe]
    return common + EXPECT_BASELINE, common + EXPECT_CANDIDATE

def _context_common(repository, target_ref, base_commit, main_commit,
                    controller_commit, run_id, run_attempt, changed_paths):
    if repository != REPOSITORY or target_ref != TARGET_REF:
        raise ValueError("Wrong repository or fixed development ref")
    if main_commit != PROTECTED_MAIN or type(base_commit) is not str or not re.fullmatch(r"[0-9a-f]{40}", base_commit):
        raise ValueError("Unreviewed protected main or invalid development commit")
    if type(controller_commit) is not str or not re.fullmatch(r"[0-9a-f]{40}", controller_commit):
        raise ValueError("Verified controller commit required")
    if type(run_id) is not str or not re.fullmatch(r"[1-9][0-9]{0,19}", run_id):
        raise ValueError("Verified Actions run ID required")
    if run_attempt != "1":
        raise ValueError("First-attempt CI only")
    if not isinstance(changed_paths, (tuple,list)) or list(changed_paths) != ["nat.py"]:
        raise ValueError("Exact nat.py-only path scope required")

def _context(repository, target_ref, recipe, base_commit, main_commit,
             controller_commit, run_id, run_attempt, changed_paths):
    _context_common(repository, target_ref, base_commit, main_commit,
                    controller_commit, run_id, run_attempt, changed_paths)
    if base_commit != recipe.base_commit:
        raise ValueError("Stale/unreviewed development commit")

def _exhausted_packet(*, base_commit, main_commit, controller_commit, run_id, run_attempt):
    return {
        "schema": SCHEMA, "status": "no-candidate", "repository": REPOSITORY,
        "target_ref": TARGET_REF, "base_commit": base_commit, "main_commit": main_commit,
        "controller_commit": controller_commit, "run_id": run_id, "run_attempt": run_attempt,
        "recipe_id": None, "changed_paths": [], "base_sha256": AUDIT_HASH,
        "candidate_sha256": None,
        "proof": {"mode": "not-applicable", "reason": "reviewed registry exhausted"},
        "remote_write_authorized": False,
        "requires_trusted_run_and_fresh_ref_verification": True,
    }

def _packet(recipe, *, base_commit, main_commit, controller_commit, run_id, run_attempt):
    baseline_harness, candidate_harness = harnesses(recipe)
    return {
        "schema": SCHEMA, "status": "candidate", "repository": REPOSITORY, "target_ref": TARGET_REF,
        "base_commit": base_commit, "main_commit": main_commit,
        "controller_commit": controller_commit, "run_id": run_id,
        "run_attempt": run_attempt, "recipe_id": recipe.recipe_id,
        "changed_paths": ["nat.py"], "base_sha256": recipe.base_sha256,
        "candidate_sha256": recipe.candidate_sha256,
        "proof": {
            "mode": "isolated-docker-positive-exits",
            "baseline_valid_controls": 7 if recipe.probe == "audit-redaction" else (3 if recipe.probe == "strict-json" else 2),
            "baseline_defects_reproduced": 10 if recipe.probe == "audit-redaction" else (15 if recipe.probe == "strict-json" else 2),
            "candidate_valid_controls": 7 if recipe.probe == "audit-redaction" else (3 if recipe.probe == "strict-json" else 2),
            "candidate_invalid_rejected": 0 if recipe.probe == "audit-redaction" else (15 if recipe.probe == "strict-json" else 2),
            **({"candidate_audit_defects_resolved": 10,
                "baseline_invalid_json": 6, "baseline_credential_exposures": 2,
                "baseline_silent_payload_changes": 2, "candidate_invalid_json": 0,
                "candidate_credential_exposures": 0, "candidate_silent_payload_changes": 0}
               if recipe.probe == "audit-redaction" else {}),
            "inherited_invalid_rejected_each": 19 if recipe.probe == "audit-redaction" else (2 if recipe.probe == "duplicates" else (4 if recipe.probe in ("constants", "strict-json") else 0)),
            "baseline_positive_exit": True, "candidate_positive_exit": True,
            "baseline_harness_sha256": sha(baseline_harness.encode()),
            "candidate_harness_sha256": sha(candidate_harness.encode()),
        },
        "remote_write_authorized": False,
        "requires_trusted_run_and_fresh_ref_verification": True,
    }

def verify(base, *, base_commit, main_commit, controller_commit, run_id,
           run_attempt="1", recipe_id=None, repository=REPOSITORY,
           target_ref=TARGET_REF, changed_paths=("nat.py",)):
    """Run both expected-outcome harnesses; only True is accepted."""
    # Only this exact terminal source has no further reviewed recipe.
    # Unknown bytes, explicit unknown recipe, or stale main still fail closed.
    if recipe_id is None and type(base) is bytes and 0 < len(base) <= MAX_SOURCE and sha(base) == AUDIT_HASH:
        _context_common(repository, target_ref, base_commit, main_commit,
                        controller_commit, run_id, run_attempt, changed_paths)
        if base_commit in (PROTECTED_MAIN, FIRST_DEVELOPMENT, SECOND_DEVELOPMENT, STRICT_DEVELOPMENT):
            raise ValueError("Terminal source cannot claim an earlier reviewed commit")
        packet = _exhausted_packet(base_commit=base_commit, main_commit=main_commit,
            controller_commit=controller_commit, run_id=run_id, run_attempt=run_attempt)
        return {**packet, "receipt_sha256": sha(canonical(packet))}
    recipe = select_recipe(base, recipe_id)
    _context(repository, target_ref, recipe, base_commit, main_commit,
             controller_commit, run_id, run_attempt, changed_paths)
    if recipe.recipe_id == "reject-json-constants-v1":
        raise ValueError("Historical partial repair superseded; not a publication candidate")
    candidate = derive(base, recipe.recipe_id)
    baseline_harness, candidate_harness = harnesses(recipe)
    # Never count a False/timeout/error on baseline as defect reproduction.
    if test_source(base.decode("utf-8"), baseline_harness) is not True:
        raise ValueError("Isolated baseline expected-outcome proof failed")
    if test_source(candidate.decode("utf-8"), candidate_harness) is not True:
        raise ValueError("Isolated candidate expected-outcome proof failed")
    packet = _packet(recipe, base_commit=base_commit, main_commit=main_commit,
                     controller_commit=controller_commit, run_id=run_id,
                     run_attempt=run_attempt)
    return {**packet, "receipt_sha256": sha(canonical(packet))}

def validate_receipt(receipt, base, *, actual_development, actual_main,
                     expected_controller, expected_run_id, target_ref=TARGET_REF):
    """Independent byte/binding check, not proof that a CI run actually passed."""
    if type(receipt) is not dict or receipt.get("status") != "candidate":
        raise ValueError("Invalid or noncandidate receipt")
    recipe = select_recipe(base, receipt.get("recipe_id"))
    if recipe.recipe_id == "reject-json-constants-v1":
        raise ValueError("Historical partial repair superseded; receipt cannot publish")
    _context(REPOSITORY, target_ref, recipe, actual_development, actual_main,
             expected_controller, expected_run_id, "1", ("nat.py",))
    expected = _packet(recipe, base_commit=actual_development, main_commit=actual_main,
                       controller_commit=expected_controller, run_id=expected_run_id,
                       run_attempt="1")
    expected["receipt_sha256"] = sha(canonical(expected))
    # Canonical bytes avoids Python equality conflating bool and 0/1.
    if canonical(receipt) != canonical(expected):
        raise ValueError("Receipt differs from exact reviewed evidence binding")
    return derive(base, recipe.recipe_id)

def _bounded_runner_file(path, runner_temp):
    p = Path(path)
    if p.is_symlink() or not p.resolve(strict=True).is_relative_to(runner_temp):
        raise ValueError("Base file must be under trusted runner temp")
    if not stat.S_ISREG(p.stat().st_mode):
        raise ValueError("Base file must be regular")
    with p.open("rb") as handle:
        data = handle.read(MAX_SOURCE + 1)
    if len(data) > MAX_SOURCE:
        raise ValueError("Base file too large")
    return data

def _write_receipt(path, runner_temp, packet):
    p = Path(path)
    if p.name in ("", ".", "..") or p.is_symlink() or not p.parent.resolve().is_relative_to(runner_temp):
        raise ValueError("Receipt output must be under trusted runner temp")
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.parent.resolve(strict=True).is_relative_to(runner_temp):
        raise ValueError("Receipt output parent escaped trusted runner temp")
    # Exclusive creation, never overwrite prior evidence or follow symlinks.
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(canonical(packet)+b"\n")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", required=True)
    parser.add_argument("--base-file", required=True)
    parser.add_argument("--base-commit", required=True)
    parser.add_argument("--main-commit", required=True)
    parser.add_argument("--recipe", choices=tuple(REGISTRY))
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        if (os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != LAB_REF or
                os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
            raise ValueError("Trusted first-attempt engineering lab required")
        runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        if not runner_temp.is_dir() or runner_temp == Path("/"):
            raise ValueError("Trusted runner temp directory required")
        base = _bounded_runner_file(args.base_file, runner_temp)
        packet = verify(base, base_commit=args.base_commit, main_commit=args.main_commit,
            controller_commit=os.environ["GITHUB_SHA"], run_id=os.environ["GITHUB_RUN_ID"],
            run_attempt=os.environ["GITHUB_RUN_ATTEMPT"], recipe_id=args.recipe)
        if args.output:
            _write_receipt(args.output, runner_temp, packet)
        print(canonical(packet).decode("ascii"))
        return 0
    except Exception as exc:
        print("Publication evidence stopped safely:", type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
