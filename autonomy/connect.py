#!/usr/bin/env python3
"""One-time owner-side activation, transferring local token via stdin, never argv."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from inference_probe import direct
from direct_review import URL

REPO="Lukesworld/Newman-Agent-Terminal"
def gh(*args, input=None):
    env={k:v for k,v in os.environ.items() if k not in ("NAT_TOKEN","NAT_CF_AI_TOKEN","AUTONOMY_TOKEN")}
    return subprocess.run(["gh",*args],input=input,text=True,check=True,stdout=subprocess.PIPE,env=env).stdout.strip()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-free",action="store_true",help="Confirm Workers Free and remaining shared quota, no paid Copilot or GitHub overage")
    p.add_argument("--enable-pr-creation",action="store_true",help="Allow GitHub Actions to create PRs; setting also permits approvals, which NAT never performs")
    p.add_argument("--activate",action="store_true",help="Enable scheduled self-build after owner merges its PR")
    p.add_argument("--run-now",action="store_true",help="Dispatch the first self-build cycle after activation")
    a=p.parse_args()
    if a.run_now and not a.activate:
        p.error("--run-now requires --activate")
    if not a.confirm_free:
        p.error("Verify both services' free billing and remaining quota first")
    try:
        cfg=json.loads((Path.home()/".config/nat/config.json").read_text())
        if cfg.get("url")!=URL:
            raise ValueError("Configure the direct account endpoint with nat.py --configure")
        token=cfg.get("token")
        if not isinstance(token,str) or not token or any(c.isspace() for c in token):
            raise ValueError("Missing token")
        # Force use of the same credential for the probe and GitHub secret.
        os.environ["NAT_URL"]=URL
        os.environ["NAT_TOKEN"]=token
        print("GitHub account:",gh("api","user","--jq",".login"))
        repo=json.loads(gh("api","repos/"+REPO))
        if repo.get("private") or repo.get("default_branch")!="main" or not repo.get("permissions",{}).get("admin"):
            raise ValueError("Expected public main repository and owner/admin access")
        if a.activate:
            gh("api","repos/"+REPO+"/contents/.github/workflows/selfbuild.yml?ref=main","--jq",".sha")
        perm="repos/"+REPO+"/actions/permissions/workflow"
        policy=json.loads(gh("api",perm))
        if not policy.get("can_approve_pull_request_reviews"):
            if not a.enable_pr_creation:
                raise ValueError("GitHub Actions PR creation disabled; use explicit --enable-pr-creation")
            gh("api","-X","PUT",perm,"-f","default_workflow_permissions="+policy["default_workflow_permissions"],
                "-F","can_approve_pull_request_reviews=true")
            if not json.loads(gh("api",perm)).get("can_approve_pull_request_reviews"):
                raise ValueError("GitHub PR creation setting not applied")
        result=direct()
        print(json.dumps(result))
        gh("secret","set","NAT_CF_AI_TOKEN","-R",REPO,input=token)
        names=json.loads(gh("secret","list","-R",REPO,"--json","name"))
        if not any(n.get("name")=="NAT_CF_AI_TOKEN" for n in names):
            raise ValueError("GitHub secret metadata not found")
        print("Dedicated AI credential stored and verified in GitHub Actions; value not displayed.")
        if a.activate:
            # Selfbuild is enabled last; all other gates must be present before any inference.
            for key,value in [("NAT_PUBLIC_AI_REVIEW_ENABLED","false"),("NAT_CF_FREE_CONFIRMED","true"),
                ("NAT_ZERO_SPEND_CONFIRMED","true"),("NAT_AUTONOMY_ENABLED","true"),
                ("NAT_PUBLIC_SOURCE_APPROVED","true"),("NAT_PUBLIC_AI_TESTED","true"),
                ("NAT_SELFBUILD_ENABLED","true")]:
                gh("variable","set",key,"-b",value,"-R",REPO)
            print("Scheduled self-build enabled. First remote inference remains unverified.")
            if a.run_now:
                gh("workflow","run","selfbuild.yml","--ref","main","-R",REPO)
                print("Dispatched first remote engineering cycle.")
        else:
            print("Credential installed; self-build activation not requested.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print("Setup stopped:",type(exc).__name__,"(no token or provider body printed)",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
