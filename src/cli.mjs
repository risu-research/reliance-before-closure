import { readFileSync } from "node:fs";
import { rely } from "../dist/rely.js";

const [certPath, actionPath, contextPath] = process.argv.slice(2);
if (!certPath || !actionPath || !contextPath) {
  console.error("usage: node src/cli.mjs CERT.json ACTION.json CONTEXT.json");
  process.exit(2);
}
const load = (p) => JSON.parse(readFileSync(p, "utf8"));
process.stdout.write(JSON.stringify(rely(load(certPath), load(actionPath), load(contextPath)))+"\n");
