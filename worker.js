// Optional Cloudflare Worker. Store all three values as Worker secrets.
// Uses the OpenAI-compatible Workers AI endpoint; not a Linux shell.
export default {
  async fetch(request, env) {
    const reply = (data, status=200) => Response.json(data, {status, headers:{'Cache-Control':'no-store'}});
    if (new URL(request.url).pathname !== '/v1/chat/completions' || request.method !== 'POST') return reply({error:'Not found'},404);
    if (!env.AGENT_TOKEN || request.headers.get('Authorization') !== `Bearer ${env.AGENT_TOKEN}`) return reply({error:'Unauthorized'},401);
    if (!env.CF_ACCOUNT_ID || !env.CF_AI_TOKEN) return reply({error:'Not configured'},503);
    const reader = request.body?.getReader();
    if (!reader) return reply({error:'Missing body'},400);
    let size=0, chunks=[];
    try { while(true) { const {done,value}=await reader.read(); if(done) break; size+=value.length; if(size>350000){await reader.cancel();return reply({error:'Too large'},413);} chunks.push(value); } }
    catch { return reply({error:'Read failed'},400); }
    let body;
    try { body=JSON.parse(await new Blob(chunks).text()); } catch {return reply({error:'Invalid JSON'},400);}
    if (!Array.isArray(body.messages) || body.messages.length>20) return reply({error:'Invalid messages'},400);
    const upstream=await fetch(`https://api.cloudflare.com/client/v4/accounts/${env.CF_ACCOUNT_ID}/ai/v1/chat/completions`, {
      method:'POST',headers:{Authorization:`Bearer ${env.CF_AI_TOKEN}`,'Content-Type':'application/json'},
      body:JSON.stringify({model:'@cf/openai/gpt-oss-20b',messages:body.messages,max_tokens:Math.min(4096,Math.max(1,Number(body.max_tokens)||4096)),stream:false})
    });
    return new Response(upstream.body,{status:upstream.status,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
  }
};
