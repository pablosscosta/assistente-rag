// Publishes the demo pages next to the built widget.js (dist/), as the static site serves them.
//
// In development the pages load the widget from src/ through the Vite dev server and talk to
// the local API. Here each page gets a plain <script src="/widget.js" defer> pointing to the
// API in DEMO_API_URL. Run after `vite build`: DEMO_API_URL=https://... node scripts/build-demo.mjs
import { readdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";

const DEV_SCRIPT = /<script\s+type="module"\s+src="\/src\/main\.ts"/g;
const DEV_API = /data-api="http:\/\/localhost:8000"/g;

const apiUrl = process.env.DEMO_API_URL;
if (!apiUrl) {
  throw new Error("Defina DEMO_API_URL com a URL da API, por exemplo https://api.exemplo.com");
}

const root = join(import.meta.dirname, "..");
const pages = (await readdir(join(root, "demo"))).filter((name) => name.endsWith(".html"));

for (const page of pages) {
  const source = await readFile(join(root, "demo", page), "utf-8");
  const usesWidget = source.match(DEV_SCRIPT) !== null;
  const published = source
    .replace(DEV_SCRIPT, '<script src="/widget.js" defer')
    .replace(DEV_API, `data-api="${apiUrl}"`);
  if (usesWidget && published.includes("localhost")) {
    throw new Error(`${page}: ainda aponta para localhost depois da troca.`);
  }
  await writeFile(join(root, "dist", page), published);
  console.log(`dist/${page}${usesWidget ? ` (API: ${apiUrl})` : ""}`);
}
