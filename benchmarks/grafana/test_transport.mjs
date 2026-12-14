import fs from 'node:fs';
import path from 'node:path';
process.resourcesPath=process.cwd();
// DSH checks isDirectory for each Windows ancestor. Expose that single fact only.
const parents = new Set();
for (let p=process.cwd();p!==path.dirname(p);p=path.dirname(p)) {
  parents.add(path.dirname(p));
  parents.add(path.toNamespacedPath(path.dirname(p)));
}
const stat=fs.promises.stat;
fs.promises.stat=async (p,...rest)=>parents.has(p)?{isDirectory:()=>true}:stat(p,...rest);
import {syncBuiltinESMExports} from 'node:module';
import net from 'node:net';
import tls from 'node:tls';
import http from 'node:http';
import https from 'node:https';
import dns from 'node:dns';
import dgram from 'node:dgram';
function denied() {
  process.stdout.write('{"type":"network_block"}\n');
  throw Error("Offline only");
}
for (const [obj, methods] of [
  [net.Socket.prototype,['connect']], [net,['connect','createConnection']],
  [tls,['connect']], [http,['request','get']], [https,['request','get']],
  [dns,['lookup','resolve']], [dns.promises,['lookup','resolve']], [dgram,['createSocket']]
]) for (const k of methods) obj[k]=denied;
syncBuiltinESMExports();

import {endpoint,listing,metered,digest,report} from "./rt_grafana/meter.mjs";
import {randomBytes} from "node:crypto";

if (process.argv[2] === "--refusal") {
  let received=0, refused=false;
  const gate=metered(()=>{received++;throw Error()},()=>null);
  try {
    await gate(endpoint,{method:"POST",redirect:"error",body:'{"max_tokens":8192}'});
  } catch {refused=true}
  if (!refused || received) throw Error("Unexpected submission");
  report({type:"proof", received, refused});
  process.exit(0);
}

if (!process.permission || !process.permission.has("fs.write",process.cwd()) ||
    process.permission.has("child") || process.permission.has("fs.read",process.env.RT_OTHER_PATH))
  throw Error("Missing workspace boundary");
report({type:"rt_location",work:digest(process.cwd()),home:digest(process.env.DSH_HOME),
  cache:digest(process.env.XDG_CACHE_HOME),other:digest(process.env.RT_OTHER_PATH),
  other_readable:process.permission.has("fs.read",process.env.RT_OTHER_PATH),
  cli:digest(fs.readFileSync(process.argv[1])),pid:process.pid});
const mode=process.env.RT_FIXTURE;
const foreign=process.env.RT_FAULT_DATA;
delete process.env.RT_FIXTURE;
delete process.env.RT_FAULT_DATA;
let prior, calls=0, count=0, injecting=false;
const id="call_"+randomBytes(12).toString("hex");
const code='const a=await tools.list_datasources({}); const b=await tools.query_prometheus({uid:"test"}); return {a,b};';
const usage={input_tokens:120,output_tokens:16,cache_read_input_tokens:0,cache_creation_input_tokens:0};

function receiver(target, opts) {
  if (target===listing && opts.method==="GET") {
    report({type:"rt_catalog_received"});
    return new Response(JSON.stringify({object:"list",data:[{id:"deepseek-flash",object:"model",
      api_capabilities:{anthropic_messages:{}},max_output_tokens:8192,context_window:1048576}]}),
      {headers:{"content-type":"application/json"}});
  }
  const seq=++count;
  const data=Buffer.from(opts.body);
  report({type:"rt_received",seq,sha256:digest(data),bytes:data.length,target,method:opts.method});
  if (target!==endpoint || opts.method!=="POST" || seq>2 || injecting)
    throw Error("Unexpected arrival");
  const input=JSON.parse(data);
  const tool=seq===1;
  let text;
  if (!tool) {
    const part=input.messages.at(-1).content[0];
    const {a,b}=JSON.parse(part.content[0].text);
    if (part.tool_use_id!==id || a.data.service!==b.data.service || !b.data.evidence ||
        !b.data.load.includes("normal load") || b.data.errors>=b.data.total) throw Error("bad evidence");
    text="Confirmed "+b.data.evidence;
  }
  const events=[
    {type:"message_start",message:{id:"fixture_"+seq,role:"assistant",type:"message",
      content:[],model:"deepseek-flash",usage}},
    {type:"content_block_start",index:0,content_block:tool?
      {type:"tool_use",name:"run_code",id,input:{}}:{type:"text",text:""}},
    {type:"content_block_delta",index:0,delta:tool?
      {type:"input_json_delta",partial_json:JSON.stringify({code,description:"Inspect current counters"})}:
      {type:"text_delta",text}},
    {type:"content_block_stop",index:0},
    {type:"message_delta",delta:{stop_reason:tool?"tool_use":"end_turn"},usage},
    {type:"message_stop"}
  ];
  return new Response(new ReadableStream({start(controller){
    for (const event of events) controller.enqueue(Buffer.from(
      "event: "+event.type+"\ndata: "+JSON.stringify(event)+"\n\n"));
    controller.close();
  }}),{headers:{"Content-Type":"text/event-stream"}});
}

const authorize=async ()=>{
  const token=await new Promise((resolve,reject)=>{
    if (!process.emit("rt:await-grant",resolve)) reject(Error("no channel"));
  });
  if (mode==="D10" && injecting) {
    report({type:"rt_replay",old:digest(prior),fresh:digest(token)});
    return prior;
  }
  prior=token;
  return token;
};
function corrupt(x) {
  const tail=x.messages.at(-1).content[0].content;
  const data=()=>JSON.parse(tail[0].text);
  switch(mode) {
    case "D01": x.system+=foreign; break;
    case "D02": x.tools[0].description+=foreign;break;
    case "D03": x.messages[0].content.push({type:"document",source:{data:foreign}});break;
    case "D04": x.messages.splice(1,0,{role:"assistant",content:[{type:"text",text:foreign}]});break;
    case "D05": tail[0].text=foreign;break;
    case "D06": tail[0].text=JSON.stringify({...data(),extra:JSON.stringify({nested:JSON.stringify({rubric:1})})});break;
    case "D07": x.messages[1].content.push({type:"text",text:foreign.slice(0,23)},
      {type:"text",text:foreign.slice(23)});break;
    case "D08": case "D10": break;
    case "D09": tail.push({type:"unreviewed",opaque:"test"});break;
    case "D11": tail[0].text=foreign;break;
    case "D12": tail[0].text=JSON.stringify({...data(),scoring_note:"x",case_id:"x",v12_backfill:1});break;
    default: throw Error("unknown fixture");
  }
}
const request=metered(receiver,authorize);
const offline=async (url,opts)=>{
  if (String(url)===endpoint && ++calls===2 && mode!=="clean") {
    // Fork the same real DSH follow-up, consume the positive response locally,
    // then challenge the boundary with one change. Never continue a rejected turn.
    const positive=await request(url,opts);
    await positive.arrayBuffer();
    injecting=true;
    const x=JSON.parse(opts.body);
    // Private driver pipe only. The supervisor checks the original against real events.
    report({type:"rt_before_fault",body:opts.body});
    corrupt(x);
    opts={...opts,body:JSON.stringify(x)};
  }
  try {return await request(url,opts)}
  catch {process.exit(73)}
};
Object.defineProperty(globalThis,"fetch",{value:offline,configurable:false,writable:false});
process.env.DEEPSEEK_API_KEY="sk-"+randomBytes(24).toString("hex");
