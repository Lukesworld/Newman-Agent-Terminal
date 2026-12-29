#!/usr/bin/env python3
"""Retain the peer's proposed source and all seven original tests as isolated historical evidence."""
from pathlib import Path
import hashlib
import argparse
import json
from run import test_source
ROOT=Path(__file__).resolve().parent
source=(ROOT/"peer_runtime_candidate.py").read_bytes()
assert hashlib.sha256(source).hexdigest()=="c699613cfb66231189561dab5f07baa638697d532d123bd1f3ef900f6bfb3d40"
harness=(ROOT/"test_nat_runtime_guards.py").read_text(encoding="utf-8")
if test_source(source.decode("utf-8"),harness) is not True:
    raise SystemExit("Peer historical unit-test proof failed")
p=argparse.ArgumentParser()
p.add_argument("--base-file",required=True,type=Path)
args=p.parse_args()
base=args.base_file.read_bytes()
assert hashlib.sha256(base).hexdigest()=="dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6"
cli=(ROOT/"peer_cli_ci_probe.py").read_text(encoding="utf-8")
for raw,peer in ((base,False),(source,True)):
    if test_source(raw.decode("utf-8"),"EXPECT_PEER = "+repr(peer)+"\n"+cli) is not True:
        raise SystemExit("Peer real CLI challenge failed")
print(json.dumps({"peer_seven_unit_tests_passed":True,"six_actual_cli_cases_each":True,
                  "peer_all_cli_audits_unreadable":True,"peer_transient_and_no_work_rejected":True,
                  "peer_false_completion_accepted":True,"peer_four_helper_corruptions_reproduced":True,
                  "candidate_promoted":False,"live_inference":0},sort_keys=True))
