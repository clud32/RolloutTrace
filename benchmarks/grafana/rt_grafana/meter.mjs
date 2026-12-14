// One final serialization, one immutable destination, one single-use grant.
// stdout is the runner's private pipe. Never forward the wire envelope to logs.
import {createHash, randomBytes} from "node:crypto";
import {writeSync} from "node:fs";

export const endpoint = "https://api.deepseek.com/anthropic/v1/messages";
export const listing = "https://api.deepseek.com/models";
export const digest = text => createHash("sha256").update(text).digest("hex");
export function report(obj) {
  const bytes = Buffer.from(JSON.stringify(obj) + "\n");
  let written = 0;
  while (written < bytes.length) {
    const n = writeSync(1, bytes, written, bytes.length - written);
    if (n <= 0) throw Error("Closed supervisor pipe");
    written += n;
  }
}

export function metered(transport, authorize) {
  const guard = process.env.RT_GUARD_ONLY === "1";
  const trial = process.env.RT_AUDIT_TRIAL;
  const run = process.env.RT_AUDIT_RUN;
  let session;
  process.once("rt:bound", id => {session = id});
  let seq = 0, stopped = false, busy = false, listed = false;
  return async (url, options) => {
    const target = String(url);
    const opts = {...options};
    if (target === listing && opts.method === "GET") {
      if (listed || stopped || guard || opts.redirect !== "error" || opts.body != null)
        throw Error("Invalid listing");
      listed = true;
      report({type:"rt_listing"});
      return transport(listing, {...opts, method:"GET", redirect:"error"});
    }
    const id = ++seq;
    const nonce = randomBytes(32).toString("hex");
    let submitted = false, attempted = false;
    try {
      if (busy || stopped || guard || target !== endpoint || opts.method !== "POST" ||
          opts.redirect !== "error" || typeof opts.body !== "string") throw Error();
      busy = true;
      const parsed = JSON.parse(opts.body);
      if (!Number.isSafeInteger(parsed.max_tokens) || parsed.max_tokens < 8192) throw Error();
      parsed.max_tokens = 8192;
      const body = JSON.stringify(parsed);
      const init = Object.freeze({...opts, method:"POST", redirect:"error", body});
      const sha256 = digest(body);
      const token = digest([nonce, run, trial, session, id, endpoint, init.method, sha256].join("\n"));
      report({type:"rt_attempt", run, trial, session, seq:id, nonce, target, method:init.method, sha256, body});
      attempted = true;
      const permit = await authorize();
      if (stopped || !session || !trial || !run || permit !== token || parsed.model !== "deepseek-flash" ||
          parsed.stream !== true || parsed.tools?.length !== 1 ||
          parsed.tools[0].name !== "run_code" || parsed.tools[0].type !== undefined) throw Error();
      submitted = true;
      const response = await transport(endpoint, init);
      report({type:"sent", seq:id, status:response.status, sha256});
      if (!response.ok) stopped = true;
      return response;
    } catch {
      stopped = true;
      report({type:submitted ? "network_error" : "rt_refused", seq:id, attempted});
      throw Error("No transport grant");
    } finally {
      busy = false;
    }
  };
}
