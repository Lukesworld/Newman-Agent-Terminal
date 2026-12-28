#!/usr/bin/env python3
"""Self-directed, bounded review of this repository. No candidate runs on the host."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request
import urllib.error

from run import ROOT, MAX_SOURCE, NoRedirect, request_review, replacement, test_source

REPO = "Lukesworld/Newman-Agent-Terminal"
PREFIX = "nat-selfbuild/"
BOT = "github-actions[bot]"
MARKER = "<!-- nat-selfbuild-v1 -->"
STATE = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "nat-selfbuild-state.json"

def digest(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()

def task_for(source):
    tree = ast.parse(source)
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    infer = functions.get("infer")
    if infer and not any(isinstance(n, ast.Constant) and n.value == "finish_reason" for n in ast.walk(infer)):
        return "Review inference completion validation and fail-closed handling"
    return "Review agent reliability, efficiency and defensive error handling"

def title_for(fingerprint):
    if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise ValueError("Invalid fingerprint")
    return "NAT self-review: " + fingerprint

def api(method, path, data=None):
    token = os.environ["GH_TOKEN"]
    url = "https://api.github.com/repos/" + REPO + path
    request = urllib.request.Request(url, method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Authorization": "Bearer "+token, "Accept": "application/vnd.github+json",
                 "Content-Type":"application/json", "X-GitHub-Api-Version":"2022-11-28"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
        raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ValueError("Oversize GitHub response")
        return json.loads(raw) if raw else None

def pages(path):
    for page in range(1, 11):
        batch = api("GET", path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        if not isinstance(batch, list):
            raise ValueError("Invalid GitHub response")
        yield from batch
        if len(batch) < 100:
            return
    raise ValueError("Backlog scan limit reached; no writes")

def trusted_issue(issue, fingerprint):
    return ("pull_request" not in issue and issue.get("user", {}).get("login") == BOT
            and issue.get("title") == title_for(fingerprint)
            and (issue.get("body") or "").startswith(MARKER))

def our_pr(pr):
    head = pr.get("head") or {}
    return ((head.get("repo") or {}).get("full_name") == REPO
            and (head.get("ref") or "").startswith(PREFIX))

def save(state):
    STATE.write_text(json.dumps(state), encoding="utf-8")
    STATE.chmod(0o600)

def load():
    return json.loads(STATE.read_text(encoding="utf-8"))

def source_now():
    path = ROOT / "nat.py"
    if path.is_symlink() or path.stat().st_size > MAX_SOURCE:
        raise ValueError("Source outside review bounds")
    return path.read_text(encoding="utf-8")

def main_sha():
    return api("GET", "/git/ref/heads/main")["object"]["sha"]

def local_sha():
    return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()

def plan():
    source = source_now()
    fingerprint = digest(source)
    commit = local_sha()
    if main_sha() != commit:
        raise ValueError("Main advanced; stale work refused")
    state = {"fingerprint":fingerprint, "commit":commit, "status":"skip"}
    save(state)
    if any(our_pr(pr) for pr in pages("/pulls?state=open")):
        print("One self-build PR already pending; no inference.")
        return
    matches = [i for i in pages("/issues?state=all") if trusted_issue(i, fingerprint)]
    if len(matches) > 1:
        raise ValueError("Ambiguous task ledger")
    if matches and matches[0]["state"] == "closed":
        print("Source already reviewed; no inference.")
        return
    if not matches:
        body = MARKER + "\n\n" + task_for(source) + "\n\n" + (
            "Scope: nat.py only, at commit " + commit + ".\n"
            "Acceptance: one bounded unique replacement, syntax validation, isolated smoke tests, "
            "no weakening of authentication, limits, sandbox, tests or approvals. "
            "No secrets, dependencies, workflow edits, network access or deployments. "
            "Draft PR and human review required.\n\n"
            "Copilot handoff: an owner may assign this issue to an eligible coding agent if its "
            "available allowance and billing policy have been independently confirmed.")
        issue = api("POST","/issues",{"title":title_for(fingerprint),"body":body})
    else:
        issue = matches[0]
    number = issue["number"]
    if type(number) is not int or number <= 0:
        raise ValueError("Invalid task ID")
    state.update(status="ready",issue=number)
    save(state)
    print(f"Self-selected task #{number}; public nat.py only.")

def propose():
    state = load()
    if state["status"] != "ready":
        return
    source = source_now()
    if digest(source) != state["fingerprint"] or local_sha() != state["commit"]:
        raise ValueError("Source changed")
    smoke = (ROOT/"autonomy/smoke.py").read_text(encoding="utf-8")
    baseline = test_source(source, smoke)
    # Only one request, using the existing atomic daily reservation. No direct API fallback.
    obj = request_review(source, baseline)
    candidate = replacement(source, obj)
    if candidate is None:
        if not baseline:
            raise ValueError("Baseline failed; no proposed repair")
        state["status"] = "no-change"
    elif not test_source(candidate, smoke):
        raise ValueError("Candidate rejected by isolated smoke tests")
    else:
        state.update(status="candidate", proposal=obj)
    save(state)
    print("Bounded review finished; no candidate executed on host.")

def publish():
    state = load()
    if state["status"] not in ("candidate", "no-change"):
        return
    source = source_now()
    fingerprint = state["fingerprint"]
    commit = state["commit"]
    if digest(source) != fingerprint or local_sha() != commit or main_sha() != commit:
        raise ValueError("Stale source; no publication")
    number = state["issue"]
    issue = api("GET",f"/issues/{number}")
    if not trusted_issue(issue, fingerprint) or issue.get("state") != "open":
        raise ValueError("Task changed; no publication")
    if any(our_pr(pr) for pr in pages("/pulls?state=open")):
        raise ValueError("Pending PR; no publication")
    if state["status"] == "no-change":
        api("POST",f"/issues/{number}/comments",{"body":"Bounded review found no justified replacement; baseline smoke tests passed."})
        api("PATCH",f"/issues/{number}",{"state":"closed"})
        print("Task closed without a change.")
        return
    candidate = replacement(source,state["proposal"])
    if candidate is None:
        raise ValueError("Missing candidate")
    # Create a new branch; never overwrite an existing ref or update main.
    branch = PREFIX + fingerprint[:24]
    api("POST","/git/refs",{"ref":"refs/heads/"+branch,"sha":commit})
    old = api("GET","/contents/nat.py?ref="+urllib.parse.quote(commit,safe=""))
    if base64.b64decode(old["content"]).decode("utf-8") != source:
        raise ValueError("Remote source mismatch")
    api("PUT","/contents/nat.py",{"branch":branch,"sha":old["sha"],
         "message":"NAT: bounded candidate for task #"+str(number),
         "content":base64.b64encode(candidate.encode()).decode("ascii")})
    pr = api("POST","/pulls",{"title":"NAT: proposed self-improvement for task #"+str(number),
        "head":branch,"base":"main","draft":True,
        "body":"Closes #"+str(number)+".\n\nOne AI-proposed exact replacement passed the isolated smoke harness. "
        "This is not a security or test-integrity proof. Review the diff and run independent tests before merging. "
        "No automatic merge or deployment."})
    print("Draft PR #"+str(pr["number"])+" created for human review.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["plan","propose","publish"])
    args = parser.parse_args()
    if (os.environ.get("GITHUB_REPOSITORY") != REPO or
        os.environ.get("GITHUB_REF") != "refs/heads/main" or
        os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
        parser.error("Trusted main first-attempt workflow required")
    try:
        {"plan":plan,"propose":propose,"publish":publish}[args.stage]()
        return 0
    except Exception as exc:
        # Never emit credentials, candidate contents or raw provider responses.
        print("Self-build stopped safely:",type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
