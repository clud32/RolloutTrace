import assert from "node:assert/strict";
import { compile } from "./dsh_bridge.mjs";
let calls = 0;
const read = (name, args) => { calls++; return { name, args }; };
assert.deepEqual(await compile('const evidence = await tools.get_evidence({evidence_id:"sample"}); return {evidence};')(read),
  { evidence: {name:"get_evidence", args:{evidence_id:"sample"}} });
assert.equal(calls, 1);
const prefix = 'const evidence = await tools.get_evidence({evidence_id:"sample"}); ';
for (const invalid of ['return process.env;', 'return await tools["get_evidence"]({});',
  'return await tools.get_evidence.constructor({});', 'return import("node:fs");',
  'return {...evidence};', 'return {__proto__: evidence};', 'return await fetch("https://example.com");',
  'return require("child_process");', 'return evidence; } process.exit(); async function x(){',
  'while (true) {} return evidence;']) assert.throws(() => compile(prefix + invalid));
assert.equal(calls, 1);
console.log("Capability interpreter: 1 positive, 10 reject before read");

