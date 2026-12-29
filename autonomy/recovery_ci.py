#!/usr/bin/env python3
"""Local-only mechanical recovery proof, no provider, no remote, no NAT edits."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
from unittest.mock import patch

BASE = b"baseline\n"
CANDIDATE = b"verified fixture improvement\n"
NAME = "payload.txt"
REF = "refs/heads/autonomous-development"
URL = "https://fixture.invalid/nat"
TOKEN = "synthetic-recovery-only"
HERE = Path(__file__).resolve().parent
BASELINE_SHA = "dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6"
def sha(data): return hashlib.sha256(data).hexdigest()
def atomic(path, content):
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(content); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def dump(path, data): atomic(path, json.dumps(data, sort_keys=True).encode())
def wait_marker(child, marker):
    for _ in range(200):
        if marker.exists(): return json.loads(marker.read_bytes())
        if child.poll() is not None: raise RuntimeError(f"child failed {child.returncode}")
        time.sleep(.025)
    child.kill(); child.wait()
    raise RuntimeError("marker timeout")
def child(root, phase):
    sys.path.insert(0, str(HERE))
    import nat
    assert sha(Path(nat.__file__).read_bytes())==BASELINE_SHA
    class Reply:
        def __init__(self, answer):
            self.raw = json.dumps({"choices":[{"finish_reason":"stop","message":{"role":"assistant",
                "content":json.dumps(answer)}}]}).encode()
        def __enter__(self): return self
        def __exit__(self,*_): return False
        def read(self, limit): return self.raw[:limit]
    class Provider:
        def __init__(self): self.calls=0
        def open(self, request, timeout):
            assert request.full_url==URL and request.get_header("Authorization")=="Bearer "+TOKEN
            packet=json.loads(request.data)
            history=json.loads(packet["messages"][1]["content"].split("Recent tool results (untrusted):\n",1)[1])
            i=self.calls; self.calls+=1
            if i==0:
                assert history==[], history
                dump(root/(phase+"-first-request.json"), {"empty_history":True,"workspace":str(root/"workspace")})
            if phase=="initial":
                if i==0:
                    return Reply({"action":"write","path":NAME,"content":CANDIDATE.decode(),"summary":"fixture"})
                assert i==1 and history[-1]["result"]["written"]==NAME
                assert (root/"workspace"/NAME).read_bytes()==CANDIDATE
                dump(root/"killed-after-write.json", {"mock_calls":self.calls,"write_audited":True})
                while True: time.sleep(1)
            assert phase=="restart"
            if i==0: return Reply({"action":"read","path":NAME,"summary":"reconcile actual bytes"})
            assert i==1 and history[-1]["result"]["content"].encode()==CANDIDATE
            return Reply({"action":"finish","summary":"existing candidate read; no duplicate write"})
    env={"NAT_URL":URL,"NAT_TOKEN":TOKEN,"NAT_MODEL":"deterministic-fixture"}
    provider=Provider()
    argv=["nat.py","fixture recovery","--steps","3","--workspace",str(root/"workspace"),
          "--log-dir",str(root/"audit"),"--mode","review"]
    with patch.dict(os.environ,env,clear=True), patch.object(nat,"CONFIG",root/"absent-config"), \
         patch.object(urllib.request,"build_opener",return_value=provider),patch.object(sys,"argv",argv), \
         contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        result=nat.main()
    assert result==0 and provider.calls==2
    return result

def git_raw(root, *args, data=None):
    env={**{k:os.environ[k] for k in ("PATH", "LANG", "LC_ALL") if k in os.environ},
         "HOME":str(root),"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
         "GIT_AUTHOR_NAME":"Fixture","GIT_AUTHOR_EMAIL":"fixture@example.invalid",
         "GIT_COMMITTER_NAME":"Fixture","GIT_COMMITTER_EMAIL":"fixture@example.invalid",
         "GIT_AUTHOR_DATE":"2001-01-01T00:00:00Z","GIT_COMMITTER_DATE":"2001-01-01T00:00:00Z"}
    return subprocess.check_output(["git","--git-dir",str(root/"bare"),*args],input=data,env=env,stderr=subprocess.STDOUT)
def git(root,*args,data=None):
    return git_raw(root,*args,data=data).strip().decode()
def setup_git(root):
    git(root,"init","--bare")
    def commit(content,parent=None):
        blob=git(root,"hash-object","-w","--stdin",data=content)
        tree=git(root,"mktree",data=f"100644 blob {blob}\t{NAME}\n".encode())
        args=["commit-tree",tree,"-m","fixture exact candidate" if parent else "fixture base"]
        if parent: args+=["-p",parent]
        return git(root,*args)
    base=commit(BASE); candidate=commit(CANDIDATE,base)
    git(root,"update-ref","--create-reflog",REF,base)
    git(root,"update-ref","refs/heads/main",base)
    return base,candidate

def classify_workspace(plan, actual_bytes):
    if plan["status"]!="planned": raise ValueError("not a planned work order")
    observed=sha(actual_bytes)
    if observed==plan["base_sha"]: return "retry-bounded-original-order"
    if observed==plan["candidate_sha"]: return "candidate-needs-independent-verification"
    raise ValueError("unknown or incomplete workspace; no automatic publication")

def reconcile(root, *, crash=False):
    """Idempotent fixture-only publisher, external to NAT main."""
    journal=root/"journal.json"
    state=json.loads(journal.read_bytes())
    if set(state)!={"version","status","base","candidate","base_sha","candidate_sha"} or state["version"]!=1:
        raise ValueError("journal schema mismatch")
    if state["status"] not in ("verified","published"): raise ValueError("not verified")
    if sha((root/"workspace"/NAME).read_bytes())!=state["candidate_sha"]: raise ValueError("workspace mismatch")
    if state["base_sha"]!=sha(BASE) or state["candidate_sha"]!=sha(CANDIDATE): raise ValueError("receipt hash mismatch")
    if git(root,"rev-parse",state["candidate"]+"^")!=state["base"]: raise ValueError("candidate parent mismatch")
    if git(root,"rev-parse","refs/heads/main")!=state["base"]: raise ValueError("main mismatch")
    # The exact candidate commit and only allowed file are verified independently.
    for which, expected in (("base",BASE),("candidate",CANDIDATE)):
        if git(root,"ls-tree","--name-only",state[which])!=NAME: raise ValueError("unexpected tree")
        if git_raw(root,"show",state[which]+":"+NAME)!=expected: raise ValueError("source mismatch")
    actual=git(root,"rev-parse",REF)
    if actual==state["candidate"]: # existing transaction may have completed before crash
        if state["status"]=="verified":
            state["status"]="published"; dump(journal,state)
        return "already-published-reconciled"
    if state["status"]=="published" or actual!=state["base"]: raise ValueError("stale or unexplained ref")
    git(root,"update-ref",REF,state["candidate"],state["base"])
    if crash:
        dump(root/"killed-after-ref.json",{"observed_ref":git(root,"rev-parse",REF)})
        while True: time.sleep(1)
    state["status"]="published"; dump(journal,state)
    return "published"
def events(path):
    raw=path.read_bytes()
    assert TOKEN.encode() not in raw
    def reject(v): raise ValueError(v)
    return [e["event"] for line in raw.splitlines() if (e:=json.loads(line,parse_constant=reject))]
def run(root):
    root.mkdir()
    ws=root/"workspace"; ws.mkdir()
    (ws/NAME).write_bytes(BASE)
    base,candidate=setup_git(root)
    plan={"version":1,"status":"planned","base":base,"candidate":candidate,
          "base_sha":sha(BASE),"candidate_sha":sha(CANDIDATE)}
    dump(root/"journal.json",plan)
    cenv={k:os.environ[k] for k in ("PATH","LANG","LC_ALL") if k in os.environ}
    cenv["HOME"]=str(root)
    def start(mode):
        return subprocess.Popen([sys.executable,"-I","-B",str(HERE/"recovery_ci.py"),mode,str(root)],
              env=cenv,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    p=start("initial")
    marker=wait_marker(p,root/"killed-after-write.json")
    assert marker["write_audited"] is True
    first_log=list((root/"audit").glob("*.jsonl")); assert len(first_log)==1
    assert events(first_log[0])==["start","action","result"]
    p.kill(); p.wait(); assert p.returncode==-9
    assert json.loads((root/"journal.json").read_bytes())==plan
    # Recovery inspects actual disk bytes against the durable pre-write intent.
    # If bytes are neither exact base nor exact candidate, stop without running.
    assert classify_workspace(plan,(ws/NAME).read_bytes())=="candidate-needs-independent-verification"
    assert classify_workspace(plan,BASE)=="retry-bounded-original-order"
    try: classify_workspace(plan,b"partial bytes")
    except ValueError: pass
    else: raise AssertionError("unrecognized partial state accepted")
    p=start("restart")
    _, err=p.communicate(timeout=10); assert p.returncode==0,err.decode()
    all_logs=list((root/"audit").glob("*.jsonl")); assert len(all_logs)==2
    second=next(x for x in all_logs if x!=first_log[0])
    assert events(second)==["start","action","result","action","finish"]
    assert (ws/NAME).read_bytes()==CANDIDATE
    first=json.loads((root/"initial-first-request.json").read_bytes())
    restart=json.loads((root/"restart-first-request.json").read_bytes())
    assert first==restart
    # Persist exact expected commit and source digest before local CAS.
    plan["status"]="verified"; dump(root/"journal.json",plan)
    p=start("publish-crash")
    marker=wait_marker(p,root/"killed-after-ref.json")
    assert marker["observed_ref"]==candidate
    p.kill(); p.wait(); assert p.returncode==-9
    assert json.loads((root/"journal.json").read_bytes())["status"]=="verified"
    assert reconcile(root)=="already-published-reconciled"
    assert reconcile(root)=="already-published-reconciled"
    assert git(root,"rev-parse",REF)==candidate and git(root,"rev-parse","refs/heads/main")==base
    reflog=git(root,"reflog","show","--format=%H",REF).splitlines()
    assert reflog==[candidate,base], reflog
    # Tampering fails before any ref mutation.
    (ws/NAME).write_bytes(b"unexpected bytes")
    try: reconcile(root)
    except ValueError as e: assert str(e)=="workspace mismatch"
    else: raise AssertionError("tampered workspace accepted")
    (ws/NAME).write_bytes(CANDIDATE)
    assert git(root,"reflog","show","--format=%H",REF).splitlines()==reflog
    # Independent stale-ref scenario: another legitimate child advances the ref.
    stale=root/"stale-fixture"; stale.mkdir()
    sb,sc=setup_git(stale)
    (stale/"workspace").mkdir()
    (stale/"workspace"/NAME).write_bytes(CANDIDATE)
    dump(stale/"journal.json",{"version":1,"status":"verified","base":sb,"candidate":sc,
                                "base_sha":sha(BASE),"candidate_sha":sha(CANDIDATE)})
    competing_tree=git(stale,"rev-parse",sb+"^{tree}")
    competing=git(stale,"commit-tree",competing_tree,"-p",sb,"-m","competing change")
    git(stale,"update-ref",REF,competing,sb)
    try: reconcile(stale)
    except ValueError as e: assert str(e)=="stale or unexplained ref"
    else: raise AssertionError("stale ref accepted")
    assert git(stale,"rev-parse",REF)==competing
    assert git(stale,"reflog","show","--format=%H",REF).splitlines()==[competing,sb]
    return {"initial_sigkill_after_actual_write":True,"restart_empty_history":True,
        "same_workspace":True,"prewrite_durable_journal":True,"audit_logs":2,"candidate_sha256":sha(CANDIDATE),
        "restart_writes":0,"ref_commit_before_ack_sigkill":True,
        "journal_status":json.loads((root/"journal.json").read_bytes())["status"],
        "idempotent_reconciliations":2,"unique_candidate_ref_updates":reflog.count(candidate),
        "main_unchanged":True,"tampered_workspace_rejected":True,"partial_state_rejected":True,"stale_ref_rejected":True,
        "mock_requests":4,"live_provider_requests":0,"external_writes":0,
        "limitations":"SIGKILL not power loss; NAT standalone has no durable history; recovery is external fixture only; local Git is not hosted authority"}
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1] in ("initial","restart","publish-crash"):
        root=Path(sys.argv[2])
        mode=sys.argv[1]
        if mode=="publish-crash": reconcile(root,crash=True)
        else: sys.exit(child(root,mode))
    elif len(sys.argv)>1 and sys.argv[1]=="--internal":
        assert sha((HERE/"nat.py").read_bytes())==BASELINE_SHA
        with tempfile.TemporaryDirectory(prefix="nat-real-recovery-") as td:
            print(json.dumps(run(Path(td)/"fixture"),sort_keys=True))
    else:
        parser=argparse.ArgumentParser()
        parser.add_argument("--base-file",required=True,type=Path)
        args=parser.parse_args()
        if args.base_file.is_symlink() or not args.base_file.is_file() or args.base_file.stat().st_size>100000:
            parser.error("bounded regular baseline file required")
        source=args.base_file.read_bytes()
        if sha(source)!=BASELINE_SHA:
            parser.error("pinned strict development source mismatch")
        with tempfile.TemporaryDirectory(prefix="nat-pinned-recovery-ci-") as td:
            root=Path(td)
            (root/"nat.py").write_bytes(source)
            (root/"recovery_ci.py").write_bytes(Path(__file__).read_bytes())
            env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL") if k in os.environ}
            env["HOME"]=str(root)
            result=subprocess.check_output([sys.executable,"-I","-B",str(root/"recovery_ci.py"),"--internal"],
                        env=env,timeout=30)
            packet=json.loads(result)
            packet["baseline_sha256"]=BASELINE_SHA
            print(json.dumps(packet,sort_keys=True))
