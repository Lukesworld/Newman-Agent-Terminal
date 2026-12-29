#!/usr/bin/env python3
"""Actual file-protocol receive-pack enforcement in a disposable Git server.

This is a synthetic local rehearsal, NOT GitHub branch protection, an
installation, a production publisher, or authorization to write real refs.
Candidate bytes are never executed. No network or credentials are used.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

TARGET = "refs/heads/autonomous-development"
MAIN = "refs/heads/main"
BASE = b"# synthetic publisher rehearsal\nvalue = 1\n"
CANDIDATE = b"# synthetic publisher rehearsal\nvalue = 2\n"
WRONG = b"# synthetic publisher rehearsal\nvalue = 3\n"
WORKFLOW = ".github/workflows/trusted.yml"
WORKFLOW_BYTES = b"name: trusted fixture\n"
MAX_SOURCE = 20_000

def sha(data):
    return hashlib.sha256(data).hexdigest()

# Installed directly by the disposable server operator, never sourced from
# the client worktree or incoming commit. Git quarantine environment is
# intentionally inherited by subprocesses so incoming objects are readable.
HOOK = r'''#!/usr/bin/env python3
import hashlib, json, pathlib, re, subprocess, sys
TARGET = "refs/heads/autonomous-development"
MAIN = "refs/heads/main"
MAX_SOURCE = 20000
SERVER = pathlib.Path(__file__).resolve().parent.parent

class Denied(Exception):
    pass

def need(ok, reason):
    if not ok:
        raise Denied(reason)

def git(*args):
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=SERVER,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10)
    return result.stdout

def ref(name):
    return git("rev-parse", "--verify", name).decode("ascii").strip()

def source(commit, digest):
    listing = git("ls-tree", "-z", commit, "--", "nat.py")
    match = re.fullmatch(rb"100644 blob ([0-9a-f]{40})\tnat\.py\0", listing)
    need(match is not None, "regular-file")
    blob = match.group(1).decode("ascii")
    size = int(git("cat-file", "-s", blob))
    need(0 < size <= MAX_SOURCE, "source-bound")
    raw = git("cat-file", "blob", blob)
    need(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest, "source-bytes")

def enforce():
    payload = sys.stdin.buffer.read(4097)
    need(0 < len(payload) <= 4096, "update-bound")
    lines = payload.splitlines()
    need(len(lines) == 1, "one-ref-only")
    match = re.fullmatch(rb"([0-9a-f]{40}) ([0-9a-f]{40}) ([^\s]+)", lines[0])
    need(match is not None, "malformed-update")
    old, new, name = [x.decode("ascii") for x in match.groups()]
    need(name == TARGET, "fixed-ref-only")
    need(old != "0"*40 and new != "0"*40 and old != new, "no-create-delete-noop")
    path = SERVER / "publication-policy.json"
    need(not path.is_symlink() and path.is_file() and path.stat().st_size <= 4096, "trusted-policy")
    policy = json.loads(path.read_text("utf-8"))
    need(type(policy) is dict, "trusted-policy")
    need(policy.get("stop") is False, "stop-or-unknown")
    need(set(policy) == {"stop","target_ref","expected_base","protected_main","base_sha256","candidate_sha256"}, "trusted-policy")
    need(policy["target_ref"] == TARGET, "trusted-policy")
    need(all(type(policy[k]) is str and re.fullmatch(r"[0-9a-f]{40}",policy[k])
             for k in ("expected_base","protected_main")), "trusted-policy")
    need(all(type(policy[k]) is str and re.fullmatch(r"[0-9a-f]{64}",policy[k])
             for k in ("base_sha256","candidate_sha256")), "trusted-policy")
    need(old == policy["expected_base"] and ref(TARGET) == old, "stale-lease")
    need(ref(MAIN) == policy["protected_main"], "protected-main")
    need(git("cat-file", "-t", new) == b"commit\n", "commit-only")
    parents = git("rev-list", "--parents", "-n", "1", new).decode("ascii").split()
    need(parents == [new, old], "one-parent-fast-forward")
    paths = git("diff-tree", "--no-commit-id", "--name-only", "--no-renames", "-r", "-z", old, new)
    need(paths == b"nat.py\0", "nat-only")
    source(old, policy["base_sha256"])
    source(new, policy["candidate_sha256"])

try:
    enforce()
except Denied as exc:
    print("NAT_TRUSTED_GATE_REJECT:"+str(exc), file=sys.stderr)
    sys.exit(1)
except Exception:
    print("NAT_TRUSTED_GATE_REJECT:internal-fail-closed", file=sys.stderr)
    sys.exit(1)
print("NAT_TRUSTED_GATE_ACCEPT", file=sys.stderr)
'''

def rehearse(race=None, *, base_bytes=BASE, candidate_bytes=CANDIDATE):
    """Real git push under a server-owned hook; only disposable local refs."""
    if (type(base_bytes) is not bytes or type(candidate_bytes) is not bytes
            or not 0 < len(base_bytes) <= MAX_SOURCE or not 0 < len(candidate_bytes) <= MAX_SOURCE
            or base_bytes == candidate_bytes or candidate_bytes == WRONG):
        raise ValueError("Invalid bounded rehearsal bytes")
    with tempfile.TemporaryDirectory(prefix="nat-publisher-rehearsal-") as td:
        root = Path(td).resolve()
        client, server, template = root/"client", root/"server.git", root/"empty-template"
        client.mkdir(); template.mkdir()
        # No inherited tokens, remote configs, agents, hooks, credential helpers
        # or env overrides. The only allowed Git transport is file.
        env = {
            "PATH": os.environ["PATH"], "HOME": str(root), "LC_ALL": "C",
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "NAT fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "NAT fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }
        def git(cwd, *args, input=None, check=True):
            return subprocess.run(["git", *args], cwd=cwd, env=env, input=input,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check, timeout=25)
        def value(cwd, *args, input=None):
            return git(cwd, *args, input=input).stdout.decode("ascii").strip()
        git(client, "init", "--initial-branch=main", "--object-format=sha1", "--template="+str(template))
        git(root, "init", "--bare", "--initial-branch=main", "--object-format=sha1",
            "--template="+str(template), str(server))
        # Construct immutable synthetic commit objects without running nat.py.
        def index(path, data, mode="100644"):
            blob = value(client, "hash-object", "-w", "--stdin", input=data)
            git(client, "update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}")
        index("nat.py", base_bytes)
        index(WORKFLOW, WORKFLOW_BYTES)
        base = value(client, "commit-tree", value(client, "write-tree"), "-m", "synthetic baseline")
        git(client, "update-ref", MAIN, base)
        url = server.as_uri()
        if not url.startswith("file://") or server.parent != root:
            raise ValueError("Fixture transport not local")
        # Initial trusted fixture seeding, before the enforcing hook exists.
        git(client, "-c", "protocol.file.allow=always", "push", url,
            f"{base}:{MAIN}", f"{base}:{TARGET}")
        def refs():
            return value(server, "for-each-ref", "--format=%(refname) %(objectname)")
        initial = refs()
        expected_initial = "\n".join(sorted([f"{MAIN} {base}",f"{TARGET} {base}"]))
        if initial != expected_initial:
            raise ValueError("Fixture seed failed")
        hook = server/"hooks"/"pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(HOOK, encoding="utf-8")
        hook.chmod(0o755)
        policy_path = server/"publication-policy.json"
        trusted_policy = {"stop": False, "target_ref": TARGET, "expected_base": base,
            "protected_main": base, "base_sha256": sha(base_bytes), "candidate_sha256": sha(candidate_bytes)}
        def policy(**changes):
            policy_path.write_text(json.dumps({**trusted_policy, **changes}), encoding="utf-8")
            policy_path.chmod(0o600)
        policy()
        def commit(message, data=candidate_bytes, extras=(), mode="100644", parents=None):
            git(client, "read-tree", base)
            index("nat.py", data, mode)
            for path, extra in extras:
                index(path, extra)
            tree = value(client, "write-tree")
            args = ["commit-tree", tree, "-m", message]
            for parent in ([base] if parents is None else parents):
                args += ["-p", parent]
            return value(client, *args)
        valid = commit("accepted fixture")
        alternate = commit("alternate replay fixture")
        wrong = commit("wrong bytes", WRONG)
        workflow = commit("trusted workflow change", extras=((WORKFLOW,b"name: changed fixture\n"),))
        extra = commit("extra file", extras=(("extra.txt",b"unexpected\n"),))
        symlink = commit("symlink mode", mode="120000")
        executable = commit("executable mode", mode="100755")
        other_parent = commit("unrelated child", data=base_bytes, parents=[])
        wrong_parent = commit("wrong parent", parents=[other_parent])
        merge = commit("merge parents", parents=[base,other_parent])
        denied = {}
        def push(*specs):
            return git(client, "-c", "protocol.file.allow=always", "push", "--porcelain", "--force",
                url, *specs, check=False)
        def deny(case, reason, *specs):
            before = refs()
            result = push(*specs)
            marker = ("NAT_TRUSTED_GATE_REJECT:"+reason).encode()
            # Never credit a DNS/transport/client/permission failure as server
            # policy proof. The actual pre-receive rejection must be observed.
            if result.returncode == 0 or marker not in result.stderr or refs() != before:
                raise ValueError("Server rejection evidence missing: "+case)
            denied[case] = reason
        if race in ("stop", "concurrent"):
            # Deterministic interleaving: run Todd's exact hook first, then hold
            # successful receive-pack requests before the real ref transaction.
            # The wrapper is fixture instrumentation, NOT a deployable hook.
            original = hook.with_name("policy-gate")
            hook.rename(original)
            hook.write_text("""#!/usr/bin/env python3
import os, pathlib, subprocess, sys, time
here = pathlib.Path(__file__).resolve().parent
result = subprocess.run([str(here / "policy-gate")], input=sys.stdin.buffer.read())
if result.returncode:
    sys.exit(result.returncode)
(here / ("admitted-" + str(os.getpid()))).touch()
deadline = time.monotonic() + 15
while not (here / "release").exists():
    if time.monotonic() > deadline:
        sys.exit(1)
    time.sleep(.01)
""", encoding="utf-8")
            hook.chmod(0o755)
            children = []
            ids = [valid] if race == "stop" else [valid, alternate]
            try:
                for oid in ids:
                    children.append(subprocess.Popen(
                        ["git", "-c", "protocol.file.allow=always", "push", "--porcelain",
                         url, f"{oid}:{TARGET}"], cwd=client, env=env,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE))
                deadline = time.monotonic() + 12
                while len(list(hook.parent.glob("admitted-*"))) != len(ids):
                    if time.monotonic() > deadline or any(c.poll() is not None for c in children):
                        raise ValueError("Race did not reproduce intended interleaving")
                    time.sleep(.01)
                if refs() != initial:
                    raise ValueError("Ref advanced before barrier")
                if race == "stop":
                    policy(stop=True)
                (hook.parent / "release").touch()
                results = [c.communicate(timeout=20) for c in children]
                codes = [c.returncode for c in children]
                if not all(b"NAT_TRUSTED_GATE_ACCEPT" in err for _, err in results):
                    raise ValueError("Missing admission evidence")
                if codes.count(0) != 1:
                    raise ValueError("Expected exactly one actual ref transaction")
                winner = ids[codes.index(0)]
                if refs() != "\n".join(sorted([f"{MAIN} {base}", f"{TARGET} {winner}"])):
                    raise ValueError("Unexpected race outcome")
                if race == "concurrent":
                    loser_error = results[1 - codes.index(0)][1]
                    if b"cannot lock ref" not in loser_error or b"expected" not in loser_error:
                        raise ValueError("No actual Git stale-ref rejection")
                return {"case": race, "admitted_before_ref_update": len(ids),
                        "successful_ref_updates": codes.count(0), "main_unchanged": True,
                        "stop_set_before_ref_update": race == "stop",
                        "stop_race_counterexample": race == "stop",
                        "concurrent_stale_ref_rejected": race == "concurrent",
                        "reconciled_observed_development_commit": winner,
                        "source_sha256": sha(candidate_bytes),
                        "remote_write_authorized": False}
            finally:
                for child in children:
                    if child.poll() is None:
                        child.kill()
                    child.communicate()
        if race is not None:
            raise ValueError("Unknown race fixture")
        deny("main", "fixed-ref-only", f"{valid}:{MAIN}")
        deny("other_branch", "fixed-ref-only", f"{valid}:refs/heads/other")
        deny("multi_ref", "one-ref-only", f"{valid}:{TARGET}", f"{valid}:refs/heads/other")
        deny("delete", "no-create-delete-noop", f":{TARGET}")
        deny("trusted_workflow", "nat-only", f"{workflow}:{TARGET}")
        deny("extra_file", "nat-only", f"{extra}:{TARGET}")
        deny("wrong_bytes", "source-bytes", f"{wrong}:{TARGET}")
        deny("symlink_mode", "regular-file", f"{symlink}:{TARGET}")
        deny("executable_mode", "regular-file", f"{executable}:{TARGET}")
        deny("wrong_parent", "one-parent-fast-forward", f"{wrong_parent}:{TARGET}")
        deny("merge_parent", "one-parent-fast-forward", f"{merge}:{TARGET}")
        policy(stop=True)
        deny("stop", "stop-or-unknown", f"{valid}:{TARGET}")
        policy(stop=None)
        deny("unknown_stop", "stop-or-unknown", f"{valid}:{TARGET}")
        policy(protected_main="a"*40)
        deny("main_mismatch", "protected-main", f"{valid}:{TARGET}")
        policy(expected_base="b"*40)
        deny("stale_expected_base", "stale-lease", f"{valid}:{TARGET}")
        policy()
        result = push(f"{valid}:{TARGET}")
        accepted = "\n".join(sorted([f"{MAIN} {base}",f"{TARGET} {valid}"]))
        if result.returncode != 0 or b"NAT_TRUSTED_GATE_ACCEPT" not in result.stderr or refs() != accepted:
            raise ValueError("Server acceptance evidence missing")
        if (git(server,"show",MAIN+":nat.py").stdout != base_bytes or
                git(server,"show",TARGET+":nat.py").stdout != candidate_bytes or
                git(server,"show",MAIN+":"+WORKFLOW).stdout != WORKFLOW_BYTES or
                git(server,"show",TARGET+":"+WORKFLOW).stdout != WORKFLOW_BYTES):
            raise ValueError("Protected branch or content changed")
        # Same reviewed bytes, different child of old expected base. A forced
        # replay reaches the hook after the first acceptance and must be denied.
        deny("replay_after_accept", "stale-lease", f"{alternate}:{TARGET}")
        if refs() != accepted:
            raise ValueError("Final refs differ")
        if value(client,"remote") or value(server,"remote"):
            raise ValueError("Unexpected remote configuration")
        return {
            "status": "disposable-local-server-rehearsal",
            "transport": "file:// receive-pack",
            "server_policy": "trusted pre-receive hook outside worktree",
            "denied": denied, "denied_count": len(denied),
            "accepted_count": 1, "main_unchanged": True,
            "only_development_ref_advanced": True, "only_nat_py_changed": True,
            "candidate_sha256": sha(candidate_bytes), "base_sha256": sha(base_bytes),
            "disposable_base_commit": base, "disposable_development_commit": valid,
            "configured_remotes": 0,
            "candidate_executed": False, "inference_calls": 0,
            "production_write_authorized": False,
            "limitation": "local hook rehearsal, not GitHub enforcement",
        }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rehearse", action="store_true", required=True)
    parser.parse_args()
    try:
        print(json.dumps(rehearse(), sort_keys=True))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        # Only a stable error type: no raw command, temp paths or environment.
        print("Publisher rehearsal stopped safely:",type(exc).__name__)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
