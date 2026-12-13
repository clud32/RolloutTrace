import assert from "node:assert/strict";
import {compile, ReplayRuntime} from "./rt_grafana/bridge.mjs";
const requests = [];
const functions = {
  list_datasources: async args => { requests.push(args); return {uid:"test"}; },
  query_prometheus: async args => { requests.push(args); return {value:1}; },
};
const code = 'const a=await tools.list_datasources({}); const b=await tools.query_prometheus({uid:"test"}); return {a,b};';
const result = await ReplayRuntime.prototype.run({
  program: code, bindings: [{global:"tools",functions}]
});
assert.deepEqual(result.value, {a:{uid:"test"},b:{value:1}});
for (const program of [
  'return await tools.shell({});',
  'return await tools["query_prometheus"]({});',
  'return process.env;',
  'return await fetch("https://example.invalid");',
  'const a=await tools.list_datasources({}); return a.uid;',
  'return {__proto__:null};',
  'return 1; } void 0; async function injected() { return 2;',
  'return eval("1");',
]) assert.throws(()=>compile(program));
assert.deepEqual(requests,[{},{uid:"test"}]);
console.log("OFFLINE synthetic PTC runtime: two bound calls, eight denials, no model");
