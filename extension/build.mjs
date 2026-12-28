// Builds the unpacked extension into dist/. API_BASE picks which backend it talks to.
import { build } from "esbuild";
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";

const apiBase = (process.env.API_BASE ?? "http://localhost:8000").replace(/\/$/, "");
const common = {
  bundle: true,
  target: "chrome120",
  define: { __API_BASE__: JSON.stringify(apiBase) },
  logLevel: "info",
};

rmSync("dist", { recursive: true, force: true });
mkdirSync("dist");

await build({ ...common, entryPoints: ["src/background.ts"], outfile: "dist/background.js", format: "esm" });
await build({ ...common, entryPoints: ["src/content/index.ts"], outfile: "dist/content.js", format: "iife" });
await build({ ...common, entryPoints: ["src/popup.ts"], outfile: "dist/popup.js", format: "iife" });

const manifest = readFileSync("manifest.template.json", "utf8").replaceAll("__API_ORIGIN__", apiBase);
writeFileSync("dist/manifest.json", manifest);
cpSync("src/popup.html", "dist/popup.html");
cpSync("src/content/content.css", "dist/content.css");
console.log(`Built dist/ for ${apiBase}`);
