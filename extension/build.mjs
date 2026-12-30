// Builds the unpacked extension into dist/. API_BASE picks which backend it talks to.
import { build } from "esbuild";
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";

const apiBase = (process.env.API_BASE ?? "http://localhost:8000").replace(/\/$/, "");
const dashboardBase = (process.env.DASHBOARD_BASE ?? "http://localhost:3000").replace(/\/$/, "");
const common = {
  bundle: true,
  target: "chrome120",
  define: { __API_BASE__: JSON.stringify(apiBase), __DASHBOARD_BASE__: JSON.stringify(dashboardBase) },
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
cpSync("src/popup.css", "dist/popup.css");
cpSync("src/fonts", "dist/fonts", { recursive: true });
mkdirSync("dist/icons");
for (const size of [16, 32, 48, 128]) cpSync(`src/icons/icon-${size}.png`, `dist/icons/icon-${size}.png`);
cpSync("src/content/content.css", "dist/content.css");
console.log(`Built dist/ for ${apiBase} (dashboard at ${dashboardBase})`);
