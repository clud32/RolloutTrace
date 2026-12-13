// Loaded before the pinned headless CLI. The model never sees a payment capability.
import { readFileSync, readSync, writeSync } from "node:fs";
const guard = process.env.RT_GUARD_ONLY === "1";
const remote = globalThis.fetch;
let counter = 0, stopped = false;
const fail = () => { stopped = true; throw Error("No transport grant"); };
function report(obj) {
  const bytes = Buffer.from(JSON.stringify(obj) + "\n");
  if (writeSync(1, bytes) !== bytes.length) fail();
}
async function request(url, opts) {
  if (guard || stopped || opts?.redirect !== "error") fail();
  if (String(url) === "https://api.deepseek.com/models" && opts.method === "GET")
    return remote(url, opts);
  if (String(url) !== "https://api.deepseek.com/anthropic/v1/messages" ||
      opts.method !== "POST" || typeof opts.body !== "string") fail();
  const body = JSON.parse(opts.body);
  if (body.model !== "deepseek-flash" || body.stream !== true ||
      !Number.isSafeInteger(body.max_tokens) || body.max_tokens < 8192 ||
      body.tools?.some(t => t.name !== "run_code" || t.type?.startsWith("web_"))) fail();
  body.max_tokens = 8192;
  const init = {...opts, body:JSON.stringify(body)};
  const seq = ++counter;
  report({type:"reserve", seq, model:body.model, max_tokens:body.max_tokens});
  const grant = Buffer.alloc(1);
  if (readSync(Number(process.env.RT_GRANT), grant) !== 1 || grant[0] !== 1) fail();
  try {
    const response = await remote(url, init);
    report({type:"sent", seq, status:response.status});
    if (!response.ok) stopped = true;
    return response;
  } catch (err) {
    stopped = true;
    report({type:"network_error", seq});
    throw err;
  }
}
Object.defineProperty(globalThis, "fetch", {value:request, configurable:false, writable:false});
if (!guard) {
  const value = readFileSync(new URL("./once", import.meta.url), "ascii");
  if (!/^sk-[A-Za-z0-9_-]{24,120}$/.test(value)) fail();
  process.env.DEEPSEEK_API_KEY = value;
}
