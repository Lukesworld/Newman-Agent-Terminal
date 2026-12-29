"""Positive CLI assertions against exact old development and rejected peer.
Prepend EXPECT_PEER = True/False; usable in run.test_source(source, harness).
All inputs are synthetic; no network, commands, credentials, or remote writes.
"""
import contextlib, hashlib, io, json, pathlib, sys, tempfile, urllib.request
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import nat
EXPECTED_HASH=("c699613cfb66231189561dab5f07baa638697d532d123bd1f3ef900f6bfb3d40"
               if EXPECT_PEER else
               "dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6")
assert hashlib.sha256(pathlib.Path(nat.__file__).read_bytes()).hexdigest()==EXPECTED_HASH
URL="https://fixture.invalid"
TOKEN="synthetic-fixture-token"
def unique(pairs):
    out={}
    for key,val in pairs:
        if key in out: raise ValueError("duplicate key")
        out[key]=val
    return out
def strict(raw):
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def finish(summary="reported no work"): return {"action":"finish","summary":summary}
def act(kind,**kw): return {"action":kind,"summary":"fixture",**kw}
class Response:
    def __init__(self,raw):self.raw=raw
    def read(self,limit):return self.raw[:limit]
    def __enter__(self):return self
    def __exit__(self,*args):return False
class Provider:
    def __init__(self,actions,token):self.actions=actions;self.token=token;self.calls=0
    def open(self,request,timeout):
        assert request.full_url==URL and request.get_header("Authorization")=="Bearer "+self.token and timeout==150
        action=self.actions[self.calls];self.calls+=1
        content=action if isinstance(action,str) else json.dumps(action)
        return Response(json.dumps({"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":content}}]}).encode())
def run(root,name,actions,token=TOKEN):
    workspace=root/(name+"-work");logs=root/(name+"-logs")
    provider=Provider(actions,token)
    args=["nat.py","fixture","--steps",str(len(actions)),"--workspace",str(workspace),"--log-dir",str(logs)]
    with patch.object(nat,"cfg",return_value=(URL,token,"fixture")),patch.object(urllib.request,"build_opener",return_value=provider),patch.object(sys,"argv",args),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        code=nat.main()
    files=list(logs.glob("*.jsonl")); assert len(files)==1
    raw=files[0].read_bytes()
    if EXPECT_PEER:
        assert b"\n" not in raw and raw.endswith(b"\\n"),name
        try: strict(raw)
        except ValueError: pass
        else: raise AssertionError("peer malformed JSONL accepted")
        # Only simple scenarios are split this way (no literal backslash-n
        # inside payload). This reconstructs observations, NOT valid JSONL.
        lines=raw[:-2].split(b"\\n")
    else:
        assert raw.endswith(b"\n"),name
        lines=raw.splitlines()
    return code,provider.calls,lines,workspace
def names(lines):
    return [strict(l)["event"] for l in lines]
def invalid_at(lines,index):
    try: strict(lines[index])
    except ValueError:return True
    return False

with tempfile.TemporaryDirectory(prefix="nat-peer-cli-") as td:
    root=pathlib.Path(td)
    # Ordinary valid control proves actual LF boundary in old source and
    # literal backslash-n regression in exact peer CLI.
    code,calls,lines,ws=run(root,"false_claim",
        [act("list",path="."),finish("all tests passed")])
    assert (code,calls)==(0,2) and names(lines)==["start","action","result","action","finish"]
    assert strict(lines[-1])["data"]=="all tests passed" and not list(ws.iterdir())
    code,calls,lines,ws=run(root,"no_work",[finish()])
    assert (code,calls)==((3,1) if EXPECT_PEER else (0,1))
    assert names(lines)==(["start","action","finish_denied","limit"] if EXPECT_PEER else ["start","action","finish"])
    code,calls,lines,ws=run(root,"recovered",
        [act("read",path="missing"),act("write",path="ok",content="verified"),
         act("read",path="ok"),finish("corrected missing file and read it")])
    assert (code,calls)==((3,4) if EXPECT_PEER else (0,4))
    assert (ws/"ok").read_text()=="verified"
    assert "error" in strict(lines[2])["data"]
    assert strict(lines[6])["data"]["content"]=="verified"
    assert names(lines)[-2:]==(["finish_denied","limit"] if EXPECT_PEER else ["action","finish"])
    code,calls,lines,_=run(root,"invalid_recovered",["not-json",act("list",path="."),finish("inspection complete")])
    assert (code,calls)==((3,3) if EXPECT_PEER else (0,3))
    assert names(lines)[1]=="invalid"
    code,calls,lines,_=run(root,"collision",[act("list",path=".",metadata={TOKEN:1,"[REDACTED]":2}),finish()])
    assert (code,calls)==(0,2) and invalid_at(lines,1)
    assert b'"[REDACTED]"' in lines[1]
    # Exact synthetic token with quotes/backslash/Unicode. Old serializer
    # leaks semantic token; peer helper redacts exact string but has bad
    # record delimiters and still fails other redaction cases.
    escaped='Long"\\é-token'
    code,calls,lines,_=run(root,"escaped",[act("list",path=".",metadata={"echo":escaped}),finish()],escaped)
    assert (code,calls)==(0,2)
    echo=strict(lines[1])["data"]["metadata"]["echo"]
    assert echo==("[REDACTED]" if EXPECT_PEER else escaped)
    if EXPECT_PEER:
        for token,payload in (
            (TOKEN,{TOKEN:1,"[REDACTED]":2}),
            ("é",{"literal":"\\u00e9","echo":"é"}),
            ("\n",{"literal":"\\n","echo":"\n"}),
            ("true",{"boolean":True}),
        ):
            try: strict(nat.audit_json(payload,token))
            except ValueError: pass
            else: raise AssertionError("peer helper corruption not reproduced")
print(json.dumps({"source_sha256":EXPECTED_HASH,"peer":EXPECT_PEER,
 "real_cli_cases":6,"helper_corruption_cases":4 if EXPECT_PEER else 0,
 "network_requests":0,"false_completion_accepted":True,
 "legitimate_no_work_denied":EXPECT_PEER,"recovery_denied":EXPECT_PEER,
 "literal_newline_regression":EXPECT_PEER,"collision_reproduced":True},sort_keys=True))
