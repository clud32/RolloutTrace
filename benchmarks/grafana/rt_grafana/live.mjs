// Container-only capability. No test configuration or fallback transport.
import {readFileSync, readSync} from "node:fs";
import {metered} from "./meter.mjs";

const request = metered(globalThis.fetch, () => {
  const grant = Buffer.alloc(64);
  if (readSync(Number(process.env.RT_GRANT), grant) !== grant.length) throw Error();
  return grant.toString("ascii");
});
Object.defineProperty(globalThis, "fetch", {value:request, configurable:false, writable:false});
if (process.env.RT_GUARD_ONLY !== "1") {
  const value = readFileSync(new URL("./once", import.meta.url), "ascii");
  if (!/^sk-[A-Za-z0-9_-]{24,120}$/.test(value)) throw Error("No capability");
  process.env.DEEPSEEK_API_KEY = value;
}
