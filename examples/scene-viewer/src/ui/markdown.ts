// Markdown to elements of the page. What an agent writes never becomes HTML: each piece is
// made here, and its HTML is shown as text.
import { openUrl } from "pytauri-next/opener";
import { lexer, type Token, type Tokens } from "marked";
import { h } from "./dom";

export const markdown = (text: string): Node[] => blocks(lexer(text));

const blocks = (tokens: Token[]): Node[] => tokens.flatMap(block);
const inlines = (tokens: Token[] = []): Node[] => tokens.flatMap(inline);

function block(token: Token): Node[] {
  switch (token.type) {
    case "space":
    case "def":
      return [];
    case "heading":
      return [h("h3", {}, ...inlines(token.tokens))];
    case "code":
      return [code(token as Tokens.Code)];
    case "blockquote":
      return [h("blockquote", {}, ...blocks(token.tokens ?? []))];
    case "hr":
      return [h("hr")];
    case "list": {
      const { ordered, start, items } = token as Tokens.List;
      const rows = items.map((item) => {
        const row = h("li", {}, ...blocks(item.tokens));
        if (item.task) row.prepend(item.checked ? "☑ " : "☐ ");
        return row;
      });
      return [ordered ? h("ol", { start: Number(start) || 1 }, ...rows) : h("ul", {}, ...rows)];
    }
    case "table": {
      const { header, rows } = token as Tokens.Table;
      const line = (cells: Tokens.TableCell[], name: "th" | "td") =>
        h("tr", {}, ...cells.map((c) => h(name, {}, ...inlines(c.tokens))));
      const table = h("table", {}, h("thead", {}, line(header, "th")));
      table.append(h("tbody", {}, ...rows.map((row) => line(row, "td"))));
      return [h("div", { className: "wide" }, table)];
    }
    case "paragraph":
      return [h("p", {}, ...inlines(token.tokens))];
    default:
      return inline(token);
  }
}

function inline(token: Token): Node[] {
  switch (token.type) {
    case "strong":
      return [h("strong", {}, ...inlines(token.tokens))];
    case "em":
      return [h("em", {}, ...inlines(token.tokens))];
    case "del":
      return [h("s", {}, ...inlines(token.tokens))];
    case "codespan":
      return [h("code", {}, (token as Tokens.Codespan).text)];
    case "br":
      return [h("br")];
    case "link":
      return [link(token as Tokens.Link)];
    case "text":
      if ("tokens" in token && token.tokens) return inlines(token.tokens);
      return [new Text((token as Tokens.Text).text)];
    case "escape":
      return [new Text((token as Tokens.Escape).text)];
    default:
      return [new Text(token.raw)];
  }
}

function link({ href, tokens }: Tokens.Link): Node {
  if (!/^(https?|mailto):/i.test(href)) return h("span", {}, ...inlines(tokens));
  const a = h("a", { href, title: href }, ...inlines(tokens));
  a.onclick = (e) => {
    e.preventDefault(); // in the browser, not in place of the app
    void openUrl(href);
  };
  return a;
}

function code({ text, lang }: Tokens.Code): Node {
  const copy = h("button", { type: "button", className: "plain copy" }, "Copy");
  copy.onclick = () => void copyText(text, copy);
  return h(
    "figure",
    {},
    h("figcaption", {}, h("span", {}, lang ?? ""), copy),
    h("pre", {}, h("code", {}, text)),
  );
}

export async function copyText(text: string, button: HTMLElement) {
  await navigator.clipboard.writeText(text);
  const before = button.textContent;
  button.textContent = "Copied";
  setTimeout(() => (button.textContent = before), 1200);
}
