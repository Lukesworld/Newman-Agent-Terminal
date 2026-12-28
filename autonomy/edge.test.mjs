import test from "node:test";
import assert from "node:assert/strict";
import edge, {DailyBudget} from "./edge.mjs";

const token = "fixture-token-not-a-real-secret-123456";
const proposal = {old:"x=1", new:"x=2", reason:"fixture"};
function fixture(result={choices:[{message:{content:JSON.stringify(proposal)}}]}) {
  let calls=0, reserved;
  let pending=Promise.resolve();
  const storage={
    get:async ()=>reserved,
    put:async (_,value)=>{reserved=value;},
    transaction(fn) {
      const next=pending.then(()=>fn(this));
      pending=next.catch(()=>{});
      return next;
    },
  };
  let object=new DailyBudget({storage},{});
  const env={
    AUTONOMY_TOKEN:token,FREE_TIER_CONFIRMED:"true",
    BUDGET:{idFromName:x=>x,get:()=>({fetch:(url,options)=>object.fetch(new Request(url,options))})},
    AI:{run:async(model,params)=>{
      calls++;
      assert.equal(model,"@cf/openai/gpt-oss-20b");
      assert.equal(params.max_tokens,1024);
      assert.equal(params.stream,false);
      assert.equal(params.tools,undefined);
      if(result instanceof Error) throw result;
      return result;
    }},
  };
  const review=(data={source:"x=1",baseline_passed:true},headers={})=>edge.fetch(new Request("https://example.invalid/review",{
    method:"POST",headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json",...headers},
    body:JSON.stringify(data)
  }),env);
  const status=()=>edge.fetch(new Request("https://example.invalid/status",{headers:{"Authorization":"Bearer "+token}}),env);
  return {review,status,env,calls:()=>calls,restart:()=>{object=new DailyBudget({storage},{});},setLast:v=>{reserved=v;}};
}
test("missing/incorrect auth and disabled state never reserve",async()=>{
  const x=fixture();
  assert.equal((await x.review(undefined,{Authorization:"Bearer "+"z".repeat(token.length)})).status,401);
  x.env.FREE_TIER_CONFIRMED="false";
  assert.equal((await x.review()).status,503);
  assert.equal(x.calls(),0);
});
test("invalid source, extra key, invalid type, oversized body denied",async()=>{
  const x=fixture();
  for (const data of [{source:"",baseline_passed:true},{source:"x",baseline_passed:"true"},{source:"x",baseline_passed:true,command:"x"},{source:"a".repeat(20001),baseline_passed:true},{source:"a".repeat(49000),baseline_passed:true}])
    assert.equal((await x.review(data)).status,400);
  assert.equal((await x.review(undefined,{"Content-Type":"text/plain"})).status,415);
  assert.equal(x.calls(),0);
  assert.equal((await (await x.status()).json()).reserved,false);
});
test("normalized proposal, concurrency, persistent reservation",async()=>{
  const x=fixture(), responses=await Promise.all(Array.from({length:12},()=>x.review()));
  assert.equal(responses.filter(r=>r.status===200).length,1);
  assert.equal(responses.filter(r=>r.status===429).length,11);
  assert.deepEqual(await responses.find(r=>r.ok).json(),{proposal});
  assert.equal(x.calls(),1);
  x.restart();
  assert.equal((await x.review()).status,429);
  assert.equal((await (await x.status()).json()).reserved,true);
});
test("upstream error consumes slot and never retries",async()=>{
  const x=fixture(new Error("fixture"));
  assert.equal((await x.review()).status,503);
  assert.equal((await x.review()).status,429);
  assert.equal(x.calls(),1);
});
test("malformed model response rejected, no raw provider data",async()=>{
  const x=fixture({choices:[{message:{content:JSON.stringify({...proposal,command:"bad"})}}]});
  const r=await x.review();
  assert.equal(r.status,503);
  assert.equal(JSON.stringify(await r.json()).includes("command"),false);
  assert.equal(x.calls(),1);
});
test("past UTC day resets but future timestamp fails closed",async()=>{
  const x=fixture({response:JSON.stringify(proposal)});
  x.setLast("2000-01-01");
  assert.equal((await x.review()).status,200);
  x.setLast("9999-01-01");
  assert.equal((await x.review()).status,429);
  assert.equal(x.calls(),1);
});
test("budget failure or false grant blocks model",async()=>{
  const x=fixture();
  x.env.BUDGET.get=()=>({fetch:async()=>{throw Error("fixture");}});
  assert.equal((await x.review()).status,503);
  x.env.BUDGET.get=()=>({fetch:async()=>Response.json({granted:false})});
  assert.equal((await x.review()).status,503);
  assert.equal(x.calls(),0);
});
