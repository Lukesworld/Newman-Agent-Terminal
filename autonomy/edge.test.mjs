import test from "node:test";
import assert from "node:assert/strict";
import edge, {DailyBudget} from "./edge.mjs";

const token = "fixture-token-not-a-real-secret-123456";
const proposal = {old:"x=1", new:"x=2", reason:"fixture"};
function chat(content=JSON.stringify(proposal),finish_reason="stop",completion_tokens=54,extra={}) {
  return {choices:[{finish_reason,message:{role:"assistant",content,...extra}}],usage:{completion_tokens}};
}
function fixture(result=chat()) {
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
      assert.equal(params.max_tokens,2048);
      assert.equal(params.reasoning_effort,"low");
      assert.deepEqual(params.response_format,{type:"json_schema",json_schema:{
        type:"object",properties:{old:{type:"string"},new:{type:"string"},reason:{type:"string"}},
        required:["old","new","reason"],additionalProperties:false
      }});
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
  const x=fixture(chat(JSON.stringify({...proposal,command:"bad"})));
  const r=await x.review();
  assert.equal(r.status,503);
  assert.equal(JSON.stringify(await r.json()).includes("command"),false);
  assert.equal(x.calls(),1);
});
test("past UTC day resets but future timestamp fails closed",async()=>{
  const x=fixture({response:proposal});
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

test("truncated or ambiguous chat completions fail closed and consume reservation",async()=>{
  const rejected=[
    chat(JSON.stringify(proposal),"length",2048),
    chat(JSON.stringify(proposal),"stop",2048),
    chat(JSON.stringify(proposal),"stop",2049),
    chat("", "stop",54),
    chat(JSON.stringify(proposal),null,54),
    chat(JSON.stringify(proposal),"tool_calls",54,{tool_calls:[{function:{name:"ignored"}}]}),
    chat(JSON.stringify(proposal),"stop",54,{refusal:"fixture"}),
    chat(JSON.stringify(proposal),"stop",54,{tool_calls:[{function:{name:"ignored"}}]}),
    {choices:[{message:{role:"assistant",content:JSON.stringify(proposal)}}]},
    {choices:[...chat().choices,...chat().choices]},
    {...chat(),status:"incomplete"},
    {...chat(),incomplete_details:{reason:"max_output_tokens"}},
    {...chat(),response:proposal},
    {response:proposal,finish_reason:"length"},
    {response:proposal,usage:{completion_tokens:2048}},
    {response:JSON.stringify(proposal)},
  ];
  for (const result of rejected) {
    const x=fixture(result);
    const r=await x.review();
    assert.equal(r.status,503);
    assert.deepEqual(await r.json(),{error:"inference unavailable; no retry until next UTC day"});
    assert.equal((await x.review()).status,429);
    assert.equal(x.calls(),1);
  }
});
test("strict JSON mode rejects fences and preserves only documented object output",async()=>{
  const fenced=fixture(chat("\x60\x60\x60json\n"+JSON.stringify(proposal)+"\n\x60\x60\x60"));
  assert.equal((await fenced.review()).status,503);
  const object=fixture({response:proposal});
  assert.deepEqual(await (await object.review()).json(),{proposal});
  const chatResult=fixture({...chat(),reasoning_content:"not returned"});
  assert.deepEqual(await (await chatResult.review()).json(),{proposal});
});
