// Writes public/llms-full.txt: the user guide, distribution and CLI/config reference in one
// Markdown file, in sidebar order (https://llmstxt.org). Run by `npm run build`.
import { readFileSync, writeFileSync, existsSync } from "node:fs";

const site = new URL("..", import.meta.url).pathname;
const config = readFileSync(`${site}.vitepress/config.ts`, "utf8");
const base = "https://pytauri-next.vercel.app";
// ponytail: the user docs only; the Rust route (advanced/) and changelogs stay out
const links = [...new Set([...config.matchAll(/link: "(\/(?:guide|distribute|reference)\/[^"]*)"/g)].map((m) => m[1]))]
  .filter((link) => link !== "/reference/rust");

const parts = [readFileSync(`${site}public/llms.txt`, "utf8").trim()];
for (const link of links) {
  const file = `${site}${link.slice(1)}${link.endsWith("/") ? "index" : ""}.md`;
  if (!existsSync(file)) throw new Error(`llms-full: no page for ${link}`);
  const text = readFileSync(file, "utf8").replace(/^---\n[\s\S]*?\n---\n/, "").trim();
  parts.push(`<!-- ${base}${link} -->\n\n${text}`);
}
writeFileSync(`${site}public/llms-full.txt`, parts.join("\n\n---\n\n") + "\n");
console.log(`llms-full.txt: ${links.length} pages`);
