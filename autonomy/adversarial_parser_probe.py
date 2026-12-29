#!/usr/bin/env python3
"""Independent, offline third-recipe parser counterexamples.

Only exact registered source bytes reach the existing restricted Docker harness.
No provider calls, network, publication, or host execution of the candidate.
Counts are observations only after both positive-assertion containers pass.
"""
import argparse
import json
from pathlib import Path
import shutil

from publication_gate import COMMON, FIRST_HASH, SECOND_HASH, THIRD_HASH, derive, sha
from run import test_source

CASES = (
    # (name, baseline outcome, candidate outcome, practical classification)
    ("inner_nan", "nan", "reject", "audit"),
    ("inner_positive_infinity", "posinf", "reject", "audit"),
    ("inner_negative_infinity", "neginf", "reject", "audit"),
    ("inner_positive_overflow", "posinf", "posinf", "audit"),
    ("inner_negative_overflow", "neginf", "neginf", "audit"),
    ("outer_duplicate_completion", "accepted", "accepted", "envelope-guard"),
    ("outer_duplicate_role", "accepted", "accepted", "envelope-guard"),
    ("outer_duplicate_success", "accepted", "accepted", "envelope-guard"),
    ("outer_nan_success", "accepted", "accepted", "envelope-guard"),
    ("outer_infinity_usage", "accepted", "accepted", "latent"),
    ("outer_negative_infinity_usage", "accepted", "accepted", "latent"),
    ("outer_overflow_usage", "accepted", "accepted", "latent"),
    ("outer_duplicate_usage", "accepted", "accepted", "latent"),
)

PROBES = r'''
import math
import tempfile
from unittest.mock import patch

# Both registered versions must still reject the earlier repair controls.
for inherited in (wire(json.dumps(EXPECTED), reason="length"),
                  valid+b" "*(2_000_001-len(valid)),
                  wire('{"action":"list","action":"finish","summary":"fixture"}'),
                  wire('{"action":"finish","summary":"fixture","metadata":{"x":0,"x":1}}')):
    try:
        invoke(inherited)
    except ValueError:
        pass
    else:
        raise AssertionError('inherited guard regressed')

def with_metadata(number):
    return wire('{"action":"finish","summary":"fixture","metadata":{"value":'+number+'}}')

raw_text = valid.decode()
assert raw_text.count('"finish_reason": "stop"') == 1
assert raw_text.count('"role": "assistant"') == 1
fixture_cases = {
    "inner_nan": with_metadata('NaN'),
    "inner_positive_infinity": with_metadata('Infinity'),
    "inner_negative_infinity": with_metadata('-Infinity'),
    "inner_positive_overflow": with_metadata('1e999'),
    "inner_negative_overflow": with_metadata('-1e999'),
    "outer_duplicate_completion": raw_text.replace('"finish_reason": "stop"', '"finish_reason": "length", "finish_reason": "stop"').encode(),
    "outer_duplicate_role": raw_text.replace('"role": "assistant"', '"role": "user", "role": "assistant"').encode(),
    "outer_duplicate_success": ('{"success":false,"success":true,"result":'+raw_text+'}').encode(),
    "outer_nan_success": ('{"success":NaN,"result":'+raw_text+'}').encode(),
    "outer_infinity_usage": ('{"usage":Infinity,"result":'+raw_text+'}').encode(),
    "outer_negative_infinity_usage": ('{"usage":-Infinity,"result":'+raw_text+'}').encode(),
    "outer_overflow_usage": ('{"usage":1e999,"result":'+raw_text+'}').encode(),
    "outer_duplicate_usage": ('{"usage":0,"usage":1,"result":'+raw_text+'}').encode(),
}

def reject_constant(value):
    raise ValueError('Nonstandard audit JSON constant: '+value)

def prove_audit_corruption(action):
    # Exercise actual NAT finish path and its real JSONL emitter. No network,
    # no subprocess or external tool, independent temporary workspace.
    with tempfile.TemporaryDirectory(prefix='nat-adversarial-') as td:
        root = pathlib.Path(td)
        args = ['nat.py','synthetic','--steps','1','--workspace',str(root/'work'),
                '--log-dir',str(root/'audit')]
        with patch.object(nat,'cfg',return_value=('https://fixture.invalid/review','synthetic-not-a-secret','fixture')), \
             patch.object(nat,'infer',return_value=action), \
             patch.object(sys,'argv',args):
            assert nat.main() == 0, 'actual finish control must succeed'
        logs = list((root/'audit').glob('*.jsonl'))
        assert len(logs) == 1
        lines = logs[0].read_text().splitlines()
        assert len(lines) == 3
        event = json.loads(lines[1])
        assert event['event'] == 'action'
        assert not math.isfinite(event['data']['metadata']['value'])
        try:
            json.loads(lines[1], parse_constant=reject_constant)
        except ValueError:
            pass
        else:
            raise AssertionError('strict JSON reader accepted corrupted audit entry')

assert set(expected_cases) == set(fixture_cases), 'case coverage drift'
for name, expected in expected_cases.items():
    raw = fixture_cases[name]
    if expected == 'reject':
        try:
            invoke(raw)
        except ValueError:
            continue
        raise AssertionError('expected exact ValueError: '+name)
    action = invoke(raw)
    if expected == 'accepted':
        assert action == EXPECTED, 'exact expected action mismatch: '+name
    else:
        assert action['action'] == 'finish' and action['summary'] == 'fixture'
        value = action['metadata']['value']
        assert type(value) is float
        if expected == 'nan': assert math.isnan(value), name
        elif expected == 'posinf': assert value == math.inf, name
        elif expected == 'neginf': assert value == -math.inf, name
        else: raise AssertionError('unknown expected outcome')
        prove_audit_corruption(action)
'''


def exact_sources(source):
    """Allow only the first or second registered source; pin both outputs."""
    if type(source) is not bytes:
        raise ValueError("Expected byte-exact source")
    if sha(source) == FIRST_HASH:
        source = derive(source, "reject-duplicate-json-v1")
    if sha(source) != SECOND_HASH:
        raise ValueError("Unreviewed third-recipe baseline")
    candidate = derive(source, "reject-json-constants-v1")
    if sha(candidate) != THIRD_HASH:
        raise ValueError("Third-recipe hash mismatch")
    return source, candidate


def harnesses():
    base = {name: before for name, before, _, _ in CASES}
    candidate = {name: after for name, _, after, _ in CASES}
    return tuple(COMMON + '\nexpected_cases = '+repr(cases)+'\n'+PROBES
                 for cases in (base, candidate))


def prove(source):
    base, candidate = exact_sources(source)
    before, after = harnesses()
    if test_source(base.decode('utf-8'), before) is not True:
        raise ValueError("Baseline positive assertion container did not pass")
    if test_source(candidate.decode('utf-8'), after) is not True:
        raise ValueError("Candidate positive assertion container did not pass")
    return {
        "mode": "isolated-docker-positive-exits",
        "base_sha256": sha(base), "candidate_sha256": sha(candidate),
        "valid_controls_each": 2, "inherited_rejected_each": 4, "cases_each": len(CASES),
        "base_counterexamples": sum(x[1] != "reject" for x in CASES),
        "candidate_counterexamples": sum(x[2] != "reject" for x in CASES),
        "candidate_fixed": [x[0] for x in CASES if x[2] == "reject"],
        "candidate_remaining": {classification: [x[0] for x in CASES
            if x[2] != "reject" and x[3] == classification]
            for classification in ("audit", "envelope-guard", "latent")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-file", required=True)
    args = parser.parse_args()
    if not shutil.which("docker"):
        raise SystemExit("Docker unavailable; no adversarial runtime proof generated")
    with Path(args.base_file).open("rb") as stream:
        source = stream.read(20_001)
    if len(source) > 20_000:
        raise ValueError("Oversized source")
    print(json.dumps(prove(source), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
