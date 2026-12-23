"""Convert the MkDocs pages (docs/) to VitePress markdown (website/).

Usage, from website/ (after `npm run api`):
    python3 scripts/migrate_mkdocs.py .. "$(ls reference/python/*.md | xargs -n1 basename | sed 's/.md$//' | paste -sd, -)"

Overwrites the converted pages: only needed while content is still written in docs/.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
DOCS = ROOT / "docs"
OUT = ROOT / "website"

# old docs path -> new website path
MAP = {
    "start/index.md": "guide/index.md",
    "start/prerequisites.md": "guide/installation.md",
    "start/create-project.md": "guide/quick-start.md",
    "start/project-structure.md": "guide/project-structure.md",
    "develop/calling-python.md": "guide/commands.md",
    "develop/calling-frontend.md": "guide/events-channels.md",
    "develop/state.md": "guide/state.md",
    "develop/configuration.md": "guide/configuration.md",
    "develop/plugins.md": "guide/plugins.md",
    "develop/store.md": "guide/store.md",
    "develop/sql.md": "guide/sql.md",
    "develop/python-plugins.md": "guide/write-a-plugin.md",
    "develop/typescript.md": "guide/typescript.md",
    "develop/debugging.md": "guide/debugging.md",
    "distribute/index.md": "distribute/index.md",
    "distribute/macos.md": "distribute/macos.md",
    "distribute/linux.md": "distribute/linux.md",
    "distribute/windows.md": "distribute/windows.md",
    "distribute/updates.md": "distribute/updates.md",
    "reference/cli.md": "reference/cli.md",
    "reference/config.md": "reference/config.md",
    "reference/rs.md": "reference/rust.md",
    "usage/concepts/index.md": "advanced/concepts/index.md",
    "usage/concepts/ipc.md": "advanced/concepts/ipc.md",
    "usage/concepts/async.md": "advanced/concepts/async.md",
    "usage/concepts/mutiprocessing.md": "advanced/concepts/multiprocessing.md",
    "usage/tutorial/index.md": "advanced/rust/index.md",
    "usage/tutorial/getting-started.md": "advanced/rust/getting-started.md",
    "usage/tutorial/using-pytauri.md": "advanced/rust/using-pytauri.md",
    "usage/tutorial/py-js-ipc.md": "advanced/rust/py-js-ipc.md",
    "usage/tutorial/state-management.md": "advanced/rust/state-management.md",
    "usage/tutorial/using-plugins.md": "advanced/rust/using-plugins.md",
    "usage/tutorial/gen-ts.md": "advanced/rust/gen-ts.md",
    "usage/tutorial/debugging.md": "advanced/rust/debugging.md",
    "usage/tutorial/build-sdist.md": "advanced/rust/build-sdist.md",
    "usage/tutorial/build-wheel.md": "advanced/rust/build-wheel.md",
    "usage/tutorial/build-standalone.md": "advanced/rust/build-standalone.md",
    "usage/tutorial/build-standalone-cython.md": "advanced/rust/build-standalone-cython.md",
    "usage/pytauri-wheel/index.md": "advanced/rust/pytauri-wheel.md",
    "usage/using-unreleased-commits.md": "advanced/rust/unreleased-commits.md",
    "CONTRIBUTING/index.md": "advanced/contributing.md",
}

ADMON = {
    "note": "info", "info": "info", "abstract": "info", "example": "details",
    "tip": "tip", "success": "tip", "question": "info",
    "warning": "warning", "failure": "danger", "danger": "danger", "bug": "danger",
}

# known modules, for cross references (filled from argv)
MODULES = sorted(sys.argv[2].split(","), key=len, reverse=True)


def api_link(ref: str) -> str | None:
    for mod in MODULES:
        if ref == mod or ref.startswith(mod + "."):
            anchor = "" if ref == mod else "#" + ref.replace(".", "-").lower()
            return f"/reference/python/{mod}{anchor}"
    return None


def snippet(spec: str) -> str:
    path, _, section = spec.partition(":")
    text = (ROOT / path).read_text("utf-8")
    if section:
        m = re.search(
            rf"^.*--8<-- \[start:{section}\].*\n(.*?)^.*--8<-- \[end:{section}\]",
            text, re.S | re.M,
        )
        text = m.group(1)
    # drop markers of other sections
    text = re.sub(r"^.*--8<-- \[(start|end):\w+\].*\n", "", text, flags=re.M)
    return text.rstrip("\n")


def inline_snippets(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        indent, spec = m.group(1), m.group(2)
        body = snippet(spec)
        return "\n".join(indent + line if line else line for line in body.split("\n"))
    return re.sub(r'^([ \t]*)--8<-- "([^"]+)"', repl, text, flags=re.M)


def dedent_block(lines: list[str], i: int) -> tuple[list[str], int]:
    """Collect the 4-space indented block starting at lines[i]."""
    block = []
    while i < len(lines) and (lines[i].startswith("    ") or lines[i].strip() == ""):
        block.append(lines[i][4:] if lines[i].startswith("    ") else "")
        i += 1
    while block and block[-1] == "":
        block.pop()
        i -= 1
    return block, i


def blocks(text: str) -> str:
    """Admonitions (!!! / ???) and tabs (===), recursively."""
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    in_fence = False
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and (m := re.match(r'^(!!!|\?\?\?\+?) (\w+)(?: "([^"]*)")?\s*$', line)):
            kind = ADMON.get(m.group(2), "info")
            if m.group(1).startswith("???"):
                kind = "details"
            title = m.group(3) or ""
            body, i = dedent_block(lines, i + 1)
            out += [f"::: {kind} {title}".rstrip(), blocks("\n".join(body)), ":::"]
            continue
        if not in_fence and re.match(r'^=== "', line):
            out.append(":::tabs")
            while i < len(lines) and (m := re.match(r'^=== "([^"]*)"', lines[i])):
                body, i = dedent_block(lines, i + 1)
                out += [f"== {m.group(1)}", blocks("\n".join(body))]
                while i < len(lines) and lines[i].strip() == "" and i + 1 < len(lines) and lines[i + 1].startswith('=== "'):
                    i += 1
            out.append(":::")
            continue
        out.append(line)
        i += 1
    return "\n".join(out)


def links(text: str, old: str, new: str) -> str:
    def repl(m: re.Match[str]) -> str:
        label, target = m.group(1), m.group(2)
        if re.match(r"^[a-z]+:|^#|^/", target):
            return m.group(0)
        path, _, frag = target.partition("#")
        path = path.rstrip("/")
        if not path.endswith(".md"):
            return m.group(0)
        resolved = os.path.normpath(os.path.join(os.path.dirname(old), path))
        dest = MAP.get(resolved)
        if dest is None:
            print(f"  unmapped link {target} in {old}", file=sys.stderr)
            return label
        rel = os.path.relpath(dest, os.path.dirname(new))
        return f"[{label}]({rel}{'#' + frag if frag else ''})"
    return re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)", repl, text)


def xrefs(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        label, ref = m.group(1), m.group(2)
        target = ref or label.strip("`")
        if "." not in target or " " in target:
            return m.group(0)
        url = api_link(target)
        shown = label if (ref or label.startswith("`")) else f"`{target}`"
        return f"[{shown}]({url})" if url else shown
    return re.sub(r"\[([^\]\^][^\]]*)\]\[([\w.]*)\]", repl, text)


def cleanup(text: str) -> str:
    text = re.sub(r"`#!\w+ ", "`", text)                 # inline highlight
    text = re.sub(r"\s*# \(\d+\)!", "", text)             # code annotations markers
    text = re.sub(r"\s*// \(\d+\)!", "", text)
    text = re.sub(r"\{ *(width|\.)[^}]*\}", "", text)    # attr lists
    text = re.sub(r'^(\s*```)(\w*) *title="([^"]+)"', lambda m: f"{m.group(1)}{m.group(2) or 'text'} [{m.group(3)}]", text, flags=re.M)
    text = re.sub(r"^(```\w+)( hl_lines=\"[^\"]*\")", r"\1", text, flags=re.M)
    text = text.replace(":material-", ":").replace(":octicons-arrow-right-24:", "→")
    return text


def convert(old: str, new: str, text: str) -> str:
    text = inline_snippets(text)
    text = blocks(text)
    text = xrefs(text)
    text = links(text, old, new)
    return cleanup(text)


if __name__ == "__main__":
    for old, new in MAP.items():
        src = DOCS / old
        if not src.is_file():
            print("missing", old, file=sys.stderr)
            continue
        dest = OUT / new
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(convert(old, new, src.read_text("utf-8")) + "\n", "utf-8")
    # changelogs
    for name, path in {
        "index": "CHANGELOG.md",
        "py-pytauri": "python/pytauri/CHANGELOG.md",
        "py-pytauri-wheel": "python/pytauri-wheel/CHANGELOG.md",
        "py-pyo3-utils": "python/pyo3-utils/CHANGELOG.md",
        "py-codelldb": "python/codelldb/CHANGELOG.md",
        "rs-pytauri": "crates/pytauri/CHANGELOG.md",
        "rs-pytauri-core": "crates/pytauri-core/CHANGELOG.md",
        "rs-tauri-plugin-pytauri": "crates/tauri-plugin-pytauri/CHANGELOG.md",
        "rs-pyo3-utils": "crates/pyo3-utils/CHANGELOG.md",
        "js-tauri-plugin-pytauri-api": "crates/tauri-plugin-pytauri/guest-js/CHANGELOG.md",
        "py-pytauri-next-cli": "python/pytauri-next-cli/CHANGELOG.md",
    }.items():
        p = ROOT / path
        if p.is_file():
            dest = OUT / "advanced" / "changelog" / f"{name}.md"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(convert("CHANGELOG/x.md", f"advanced/changelog/{name}.md", p.read_text("utf-8")) + "\n", "utf-8")
