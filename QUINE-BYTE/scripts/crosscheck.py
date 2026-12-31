"""Cross-runtime deterministic trajectory comparison."""
import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
import reference as q
checkpoints=[0,1,2,7,31,127,255,256,1024,4096,10000]
py=q.Engine()
states={0:py.state}
for i in range(1,max(checkpoints)+1):
    py.step()
    if i in checkpoints: states[i]=py.state
js=r"""
const q=require('./QUINE-BYTE/engine/engine');
const e=new q.Engine(), out={0:e.state};
const targets=new Set([1,2,7,31,127,255,256,1024,4096,10000]);
for(let i=1;i<=10000;i++){e.step();if(targets.has(i))out[i]=e.state;}
process.stdout.write(JSON.stringify(out));
"""
result=subprocess.check_output(["node","-e",js],cwd=ROOT.parent.parent,text=True)
js_states={int(k):v for k,v in json.loads(result).items()}
if states != js_states:
    raise SystemExit(f"cross-runtime mismatch: python={states}, javascript={js_states}")
# Fresh instance reconstruction from the same serialized spec and checkpoint.
checkpoint=q.make_checkpoint(py.generation,py.state,history=py.history)
fresh=q.Engine.from_checkpoint(json.loads(json.dumps(checkpoint)))
for _ in range(2048):
    if py.step()!=fresh.step(): raise SystemExit("reconstruction continuation mismatch")
print("PASS: Python/JavaScript checkpoints agree; fresh-instance reconstruction continues identically for 2048 steps.")
