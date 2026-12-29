#!/usr/bin/env python3
"""Read-only remote publication preflight. A successful audit is never write authority."""
import argparse
import hashlib
import json
import os
import re
import unittest
import urllib.request
from pathlib import Path

REPO = "Lukesworld/Newman-Agent-Terminal"
MAIN = "5341cc406a6f4bc37ad56a83b056b9040503142b"
BRANCHES = ("main", "nat-controller-lab-v2", "autonomous-development")
API = "https://api.github.com/repos/" + REPO
HEX = re.compile(r"[0-9a-f]{40}\Z")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def get(path, token):
    if not token:
        raise ValueError("Missing read-only audit token")
    req = urllib.request.Request(API + path, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "NAT-publication-audit/1"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=15) as response:
        raw = response.read(512001)
    if len(raw) > 512000:
        raise ValueError("Audit response exceeds bounds")
    return json.loads(raw)

def digest(packet):
    return hashlib.sha256(json.dumps(packet, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("ascii")).hexdigest()

def evaluate(branches, rulesets, receipt, lab_sha, run_id):
    if set(branches) != set(BRANCHES) or type(rulesets) is not list:
        raise ValueError("Incomplete remote metadata")
    heads, protected = {}, {}
    for name in BRANCHES:
        row = branches[name]
        if row.get("name") != name:
            raise ValueError("Unexpected branch name")
        head, flag = row.get("commit", {}).get("sha"), row.get("protected")
        if type(head) is not str or not HEX.fullmatch(head) or type(flag) is not bool:
            raise ValueError("Unknown branch state")
        heads[name], protected[name] = head, flag
    if (heads["main"] != MAIN or heads["nat-controller-lab-v2"] != lab_sha
            or receipt.get("schema") != "nat-publication-evidence-v1"
            or receipt.get("repository") != REPO
            or receipt.get("target_ref") != "refs/heads/autonomous-development"
            or receipt.get("main_commit") != MAIN
            or receipt.get("controller_commit") != lab_sha
            or receipt.get("run_id") != run_id or receipt.get("run_attempt") != "1"
            or receipt.get("base_commit") != heads["autonomous-development"]
            or receipt.get("remote_write_authorized") is not False
            or receipt.get("status") not in ("candidate", "no-candidate")
            or receipt.get("receipt_sha256") != digest({k:v for k,v in receipt.items() if k != "receipt_sha256"})):
        raise ValueError("Stale or mismatched publication evidence")
    if any(type(row) is not dict or row.get("enforcement") not in
           ("active", "evaluate", "disabled") for row in rulesets):
        raise ValueError("Unknown ruleset state")
    active = sum(row["enforcement"] == "active" for row in rulesets)
    blockers = ["server-enforced branch-scoped publisher identity not independently attested",
                "protected emergency stop and trusted controller authorization not independently attested"]
    blockers += ["unprotected branch: " + name for name in BRANCHES if not protected[name]]
    if not active:
        blockers.append("no active repository ruleset observed")
    if receipt["status"] == "no-candidate":
        blockers.append("reviewed registry exhausted")
    return {"schema":"nat-publisher-readiness-v1", "repository":REPO,
            "run_id":run_id, "controller_commit":lab_sha, "status":"blocked",
            "heads":heads, "protected_flags":protected,
            "active_rulesets_observed":active, "receipt_status":receipt["status"],
            "receipt_sha256":receipt["receipt_sha256"], "blockers":blockers,
            "remote_write_authorized":False}

class Tests(unittest.TestCase):
    def setUp(self):
        self.lab, self.dev, self.run = "a"*40, "b"*40, "123"
        self.rows = {name:{"name":name,"protected":False,"commit":{"sha":head}}
                     for name,head in zip(BRANCHES,(MAIN,self.lab,self.dev))}
        self.receipt = {"schema":"nat-publication-evidence-v1","repository":REPO,
            "target_ref":"refs/heads/autonomous-development","main_commit":MAIN,
            "controller_commit":self.lab,"base_commit":self.dev,"run_id":self.run,
            "run_attempt":"1","remote_write_authorized":False,"status":"no-candidate"}
    def check(self, rules=()):
        self.receipt.pop("receipt_sha256",None)
        self.receipt["receipt_sha256"] = digest(self.receipt)
        return evaluate(self.rows,list(rules),self.receipt,self.lab,self.run)
    def test_missing_protection(self):
        result = self.check()
        self.assertEqual(result["status"],"blocked")
        self.assertEqual(len(result["blockers"]),7)
    def test_flags_are_not_authority(self):
        for row in self.rows.values(): row["protected"] = True
        self.receipt["status"] = "candidate"
        self.assertIs(self.check([{"enforcement":"active"}])["remote_write_authorized"],False)
    def test_stale_each_branch(self):
        for name in BRANCHES:
            with self.subTest(name=name):
                old = self.rows[name]["commit"]["sha"]
                self.rows[name]["commit"]["sha"] = "c"*40
                with self.assertRaises(ValueError): self.check()
                self.rows[name]["commit"]["sha"] = old
    def test_wrong_target(self):
        self.receipt["target_ref"]="refs/heads/main"
        with self.assertRaises(ValueError): self.check()
    def test_forged_authority(self):
        self.receipt["remote_write_authorized"]=True
        with self.assertRaises(ValueError): self.check()
    def test_wrong_run(self):
        self.receipt["run_id"]="124"
        with self.assertRaises(ValueError): self.check()
    def test_unknown_protection(self):
        self.rows["main"]["protected"]=None
        with self.assertRaises(ValueError): self.check()
    def test_unknown_rules(self):
        with self.assertRaises(ValueError): self.check([{}])
    def test_missing_branch(self):
        del self.rows["main"]
        with self.assertRaises(ValueError): self.check()
    def test_tampered_receipt(self):
        self.check()
        self.receipt["status"]="candidate"
        with self.assertRaises(ValueError):
            evaluate(self.rows,[],self.receipt,self.lab,self.run)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--receipt")
    args=p.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    try:
        if (os.environ.get("GITHUB_REPOSITORY") != REPO or
                os.environ.get("GITHUB_REF") != "refs/heads/nat-controller-lab-v2" or
                os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
            raise ValueError("Wrong lab context")
        path=Path(args.receipt)
        temp=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(temp) or not path.is_file() or path.stat().st_size>65536:
            raise ValueError("Invalid receipt file")
        token=os.environ.get("NAT_AUDIT_TOKEN")
        rows={name:get("/branches/"+name,token) for name in BRANCHES}
        # Observed first page only; never infer effective restrictions or bypass actors.
        rules=get("/rulesets?per_page=100",token)
        result=evaluate(rows,rules,json.loads(path.read_bytes()),os.environ["GITHUB_SHA"],os.environ["GITHUB_RUN_ID"])
        rendered=json.dumps(result,sort_keys=True)
        print(rendered)
        out=temp/"nat-publisher-readiness.json"
        with out.open("x",encoding="utf-8") as handle: handle.write(rendered+"\n")
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as handle:
            handle.write("\n## Publisher readiness: BLOCKED\n\n" +
                         "\n".join("- "+x for x in result["blockers"])+"\n")
        return 0 # Audit succeeded, not publication authorized.
    except Exception as exc:
        print("Publisher readiness: BLOCKED; audit failed:",type(exc).__name__)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
