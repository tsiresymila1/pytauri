"""Generate the Python API reference (`reference/python/*.md`) from the sources with griffe.

Run from `website/`: `npm run api` (needs the repo `.venv`, which has griffe).
One page per public module; anchors are the dotted path with `-`, e.g.
`pytauri.App.run` -> `/reference/python/pytauri#pytauri-app-run`.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import griffe

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "website" / "reference" / "python"
SEARCH_PATHS = [
    ROOT / "python/pytauri/src",
    ROOT / "python/pytauri-wheel/python",
    ROOT / "python/pyo3-utils/src",
    ROOT / "python/codelldb/src",
]
PACKAGES = ["pytauri", "pytauri_plugins", "pytauri_utils", "pytauri_wheel", "pyo3_utils", "codelldb"]

ADMON = {"note": "info", "info": "info", "tip": "tip", "warning": "warning",
         "danger": "danger", "example": "details", "see also": "info"}


def is_public(name: str) -> bool:
    return not name.startswith("_") or (name.startswith("__") and name.endswith("__") and name == "__init__")


def anchor(path: str) -> str:
    return path.replace(".", "-").lower()


def walk(module: griffe.Module) -> list[griffe.Module]:
    found = [module]
    for name, member in sorted(module.modules.items()):
        if name.startswith("_") or member.is_alias:
            continue
        found += walk(member)
    return found


# ---------------------------------------------------------------- markdown


def escape(text: str, modules: list[str]) -> str:
    """Docstring markdown -> VitePress markdown (outside code fences)."""
    out, fence = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
            out.append(line)
            continue
        if not fence:
            line = re.sub(r"^(#+) (.*)", r"**\2**", line)  # no headings in docstrings
            parts = re.split(r"(`[^`]*`)", line)
            for i in range(0, len(parts), 2):  # outside inline code
                p = parts[i].replace("{{", "&#123;&#123;")
                p = re.sub(r"<(?!https?://|/|!--)(?=[A-Za-z])", "&lt;", p)
                parts[i] = p
            line = "".join(parts)
            line = xrefs(line, modules)
        out.append(line)
    return admonitions("\n".join(out))


def xrefs(line: str, modules: list[str]) -> str:
    def repl(m: re.Match[str]) -> str:
        label, ref = m.group(1), m.group(2)
        target = ref or label.strip("`")
        if "." not in target or " " in target:
            return m.group(0)
        url = link(target, modules)
        shown = label if (ref or label.startswith("`")) else f"`{target}`"
        return f"[{shown}]({url})" if url else shown

    return re.sub(r"\[([^\]\^][^\]]*)\]\[([\w.]*)\]", repl, line)


def link(ref: str, modules: list[str]) -> str | None:
    for mod in modules:  # longest first
        if ref == mod or ref.startswith(mod + "."):
            return f"/reference/python/{mod}" + ("" if ref == mod else f"#{anchor(ref)}")
    return None


def admonitions(text: str) -> str:
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        m = re.match(r'^(\s*)(!!!|\?\?\?\+?) (\w+)(?: "([^"]*)")?\s*$', lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        ind = m.group(1)
        kind = "details" if m.group(2).startswith("?") else ADMON.get(m.group(3), "info")
        body, i = [], i + 1
        while i < len(lines) and (lines[i].startswith(ind + "    ") or not lines[i].strip()):
            body.append(lines[i][len(ind) + 4:])
            i += 1
        while body and not body[-1].strip():
            body.pop()
        out += [f"{ind}::: {kind} {m.group(4) or ''}".rstrip(), admonitions("\n".join(body)), f"{ind}:::", ""]
    return "\n".join(out)


def ann(value: object) -> str:
    return "" if value is None else str(value)


def signature(obj: griffe.Object, name: str) -> str:
    if isinstance(obj, griffe.Class):
        init = obj.members.get("__init__")
        if isinstance(init, griffe.Function):
            return name + fmt_params(init.parameters, skip_self=True)
        return f"class {name}"
    if isinstance(obj, griffe.Function):
        prefix = "async def" if "async" in obj.labels else "def"
        ret = ann(obj.returns)
        return f"{prefix} {name}{fmt_params(obj.parameters, skip_self=isinstance(obj.parent, griffe.Class))}" + (f" -> {ret}" if ret else "")
    if isinstance(obj, griffe.Attribute):
        s = name + (f": {ann(obj.annotation)}" if obj.annotation else "")
        if obj.value is not None and len(str(obj.value)) < 80:
            s += f" = {obj.value}"
        return s
    return name


def fmt_params(params: griffe.Parameters, *, skip_self: bool = False) -> str:
    out, slash_done, star_done = [], False, False
    plist = list(params)
    if skip_self and plist and plist[0].name in {"self", "cls"}:
        plist = plist[1:]
    kinds = griffe.ParameterKind
    has_posonly = any(p.kind is kinds.positional_only for p in plist)
    for p in plist:
        if has_posonly and not slash_done and p.kind is not kinds.positional_only:
            out.append("/")
            slash_done = True
        if p.kind is kinds.keyword_only and not star_done:
            out.append("*")
            star_done = True
        if p.kind is kinds.var_positional:
            star_done = True
            text = f"*{p.name}"
        elif p.kind is kinds.var_keyword:
            text = f"**{p.name}"
        else:
            text = p.name
        if p.annotation is not None:
            text += f": {p.annotation}"
        if p.default is not None:
            text += f" = {p.default}"
        out.append(text)
    if has_posonly and not slash_done:
        out.append("/")
    one_line = "(" + ", ".join(out) + ")"
    if len(one_line) <= 80:
        return one_line
    return "(\n" + "".join(f"    {o},\n" for o in out) + ")"


def docstring(obj: griffe.Object, modules: list[str]) -> str:
    if obj.docstring is None:
        return ""
    sections = obj.docstring.parse("google")
    out: list[str] = []
    for s in sections:
        kind = s.kind.value
        if kind == "text":
            out.append(escape(s.value, modules))
        elif kind in {"parameters", "other parameters", "attributes"}:
            title = "Parameters" if kind == "parameters" else kind.capitalize()
            rows = [f"| `{p.name}` | {cell(ann(p.annotation))} | {cell(escape(p.description, modules))} |" for p in s.value]
            out.append(f"**{title}**\n\n| Name | Type | Description |\n|---|---|---|\n" + "\n".join(rows))
        elif kind in {"returns", "yields", "receives"}:
            items = [f"- {code(ann(r.annotation))}{' — ' if r.description else ''}{escape(r.description, modules)}" for r in s.value]
            out.append(f"**{kind.capitalize()}**\n\n" + "\n".join(items))
        elif kind in {"raises", "warns"}:
            items = [f"- {code(ann(r.annotation))}: {escape(r.description, modules)}" for r in s.value]
            out.append(f"**{kind.capitalize()}**\n\n" + "\n".join(items))
        elif kind == "examples":
            parts = []
            for sub_kind, text in s.value:
                parts.append(f"```python\n{text}\n```" if sub_kind.value == "examples" else escape(text, modules))
            out.append("**Examples**\n\n" + "\n\n".join(parts))
        elif kind == "admonition":
            a = s.value
            box = ADMON.get(str(a.annotation).lower(), "info")
            out.append(f"::: {box} {s.title or ''}".rstrip() + f"\n{escape(a.description, modules)}\n:::")
        else:
            out.append(escape(str(s.value), modules))
    return "\n\n".join(out)


def code(s: str) -> str:
    return f"`{s}`" if s else ""


def cell(s: str) -> str:
    s = s.replace("\n", " ").replace("|", "\\|")
    return f"`{s}`" if s and not s.startswith("`") and "[" not in s and "**" not in s and " " not in s.strip() else s


def kind_of(obj: griffe.Object) -> str:
    if isinstance(obj, griffe.Class):
        return "class"
    if isinstance(obj, griffe.Function):
        return "method" if isinstance(obj.parent, griffe.Class) else "function"
    if isinstance(obj, griffe.Attribute):
        return "attribute"
    return obj.kind.value


def resolve(member: griffe.Object | griffe.Alias) -> griffe.Object | None:
    try:
        return member.final_target if member.is_alias else member  # type: ignore[union-attr]
    except (griffe.AliasResolutionError, griffe.CyclicAliasError):
        return None


def public_members(obj: griffe.Object) -> list[tuple[str, griffe.Object]]:
    if isinstance(obj, griffe.Module) and obj.exports is not None:
        names = [str(n) for n in obj.exports]
    else:
        names = [n for n in obj.members if is_public(n)]
    out = []
    for name in names:
        member = obj.members.get(name)
        if member is None:
            continue
        target = resolve(member)
        if target is None or isinstance(target, griffe.Module):
            continue
        if name == "__init__":
            continue
        out.append((name, target))
    return out


def render_member(path: str, name: str, obj: griffe.Object, level: int, modules: list[str]) -> str:
    h = "#" * level
    kind = kind_of(obj)
    labels = [lb for lb in sorted(obj.labels) if lb in {"property", "classmethod", "staticmethod", "async", "abstractmethod"}]
    badges = " ".join(f'<Badge type="info" text="{t}" />' for t in [kind, *labels])
    deprecated = getattr(obj, "deprecated", None)
    if deprecated:
        badges += ' <Badge type="danger" text="deprecated" />'
    parts = [f"{h} {name} {badges} {{#{anchor(path)}}}", f"```python\n{signature(obj, name)}\n```"]
    if isinstance(obj, griffe.Class) and obj.bases:
        parts.append("**Bases:** " + ", ".join(f"`{b}`" for b in obj.bases))
    doc = docstring(obj, modules)
    if doc:
        parts.append(doc)
    if isinstance(obj, griffe.Class) and level < 4:
        for sub_name, sub in public_members(obj):
            if sub.docstring is None and isinstance(sub, griffe.Function) and sub_name.startswith("__"):
                continue
            parts.append(render_member(f"{path}.{sub_name}", sub_name, sub, level + 1, modules))
    return "\n\n".join(parts)


def render_module(module: griffe.Module, modules: list[str]) -> str:
    path = module.path
    out = [f"---\noutline: [2, 3]\n---\n\n# {path}"]
    doc = docstring(module, modules)
    if doc:
        out.append(doc)
    subs = [m for n, m in sorted(module.modules.items()) if not n.startswith("_") and not m.is_alias]
    if subs:
        out.append("**Submodules**\n\n" + "\n".join(f"- [{m.path}](/reference/python/{m.path})" for m in subs))
    for name, obj in public_members(module):
        out.append(render_member(f"{path}.{name}", name, obj, 2, modules))
    return "\n\n".join(out) + "\n"


def main() -> int:
    loader = griffe.GriffeLoader(search_paths=[str(p) for p in SEARCH_PATHS], docstring_parser="google")
    roots = [loader.load(p) for p in PACKAGES]
    loader.resolve_aliases(implicit=False, external=False)
    modules = [m for root in roots for m in walk(root)]  # type: ignore[arg-type]
    names = sorted((m.path for m in modules), key=len, reverse=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.md"):
        old.unlink()
    pages = {m.path: render_module(m, names) for m in modules}
    anchors = {path: set(re.findall(r"\{#([^}]+)\}", text)) for path, text in pages.items()}

    def existing(m: re.Match[str]) -> str:  # a link to nothing is only its text
        label, page, section = m.groups()
        found = page in pages and (not section or section in anchors[page])
        return m.group(0) if found else label

    for path, text in pages.items():
        text = re.sub(r"\[([^\]]+)\]\(/reference/python/([\w.]+)(?:#([^)]+))?\)", existing, text)
        (OUT / f"{path}.md").write_text(text, "utf-8")
    # sidebar data for .vitepress/config.ts; the raw bindings (`ffi`) are only linked to
    tree = [{"text": r.path, "items": [{"text": m.path, "link": f"/reference/python/{m.path}"} for m in walk(r) if ".ffi" not in m.path]} for r in roots]  # type: ignore[arg-type]
    (OUT / "sidebar.json").write_text(json.dumps(tree, indent=2), "utf-8")
    print(f"{len(modules)} modules -> {OUT}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
