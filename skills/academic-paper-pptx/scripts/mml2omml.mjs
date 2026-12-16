#!/usr/bin/env node
// V4.1.0 方案B：从 stdin 读完整 MathML，调用 mathml2omml 输出 OMML；异常写 stderr 并非零退出。
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

async function main() {
  const moduleArg = process.argv[2];
  if (!moduleArg) {
    throw new Error("Usage: node mml2omml.mjs <path-to-mathml2omml-dist-index.js>");
  }
  const mathml = readFileSync(0, "utf8");
  const mod = await import(pathToFileURL(moduleArg).href);
  const mml2omml = mod.mml2omml ?? mod.default?.mml2omml ?? mod.default;
  if (typeof mml2omml !== "function") {
    throw new Error("mml2omml export not found in " + moduleArg);
  }
  process.stdout.write(mml2omml(mathml));
}

main().catch((err) => {
  process.stderr.write((err && err.stack ? err.stack : String(err)) + "\n");
  process.exitCode = 1;
});
