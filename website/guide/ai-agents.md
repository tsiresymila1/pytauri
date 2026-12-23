# AI Agents

PyTauri Next ships an **agent skill**: instructions that teach AI coding agents (Claude
Code, Claude.ai, and any agent that reads `SKILL.md` files) how to create, extend and
ship a PyTauri Next app: the project layout, commands, events, concurrency (long
commands, background tasks, `lifespan`, a FastAPI server), windows, tray and menus,
plugins, `app.toml`, tests, the CLI, packaging, and the mistakes to avoid. With it, an agent writes code that matches
the current API instead of guessing from older pytauri or Tauri examples.

## Install

::: code-group

```bash [Claude Code (this project)]
mkdir -p .claude/skills
curl -sL https://pytauri-next.vercel.app/skills/pytauri-next.tar.gz | tar -xz -C .claude/skills
```

```bash [Claude Code (all projects)]
mkdir -p ~/.claude/skills
curl -sL https://pytauri-next.vercel.app/skills/pytauri-next.tar.gz | tar -xz -C ~/.claude/skills
```

:::

**Claude.ai / Claude desktop**: download
[pytauri-next.skill](https://pytauri-next.vercel.app/skills/pytauri-next.skill) and upload
it in *Settings → Capabilities → Skills*.

The agent then uses it on its own whenever you ask for something like *"make me a desktop
app in Python to rename photos"*, *"add a settings page saved with the store plugin"* or
*"run a FastAPI server inside the app"*.

**Other agents** (Cursor, Copilot, Codex, Windsurf...): point them to the docs in your
project's `AGENTS.md` (or `.cursor/rules`, `.github/copilot-instructions.md`):

```md
This is a PyTauri Next app (Python backend, web frontend, Tauri 2).
Before changing it, read https://pytauri-next.vercel.app/skills/pytauri-next/SKILL.md
and follow it; the full docs are at https://pytauri-next.vercel.app/llms-full.txt.
```

## What's inside

| File | Content |
|---|---|
| [`SKILL.md`](https://pytauri-next.vercel.app/skills/pytauri-next/SKILL.md) | the workflow: create, write commands, call them, plugins, dev, build, verify |
| `references/architecture.md` | default layout of the Python package (layers, naming), used when you do not ask for another |
| `references/python-api.md` | commands, channels, events, concurrency (long commands, background tasks, `lifespan`, FastAPI), state, windows, tray and menus, exit and errors, testing |
| `references/plugins.md` | native plugins, store / sql / log / keyring, writing plugins |
| `references/config.md` | `app.toml`, capabilities, `[tool.pytauri-next]` |
| `references/distribute.md` | bundles per OS, icons, signing, updates, CI |
| `references/cli.md` | every `pytauri-next` command and flag |

The source lives in the repository, in
[`skills/pytauri-next/`](https://github.com/tsiresymila1/pytauri/tree/main/skills/pytauri-next).

## llms.txt

For agents and tools that read [`llms.txt`](https://llmstxt.org):

- <https://pytauri-next.vercel.app/llms.txt>: an index of this documentation, with the
  facts an agent most often gets wrong;
- <https://pytauri-next.vercel.app/llms-full.txt>: the whole guide, distribution and
  CLI/config reference in one file, to paste into a chat or a context window.

## Tips

- Ask the agent to verify its work: `uv run pytauri-next test` (tests of the commands),
  `uv run pytauri-next gen-ts` + `npx tsc --noEmit` (frontend types), `uv run
  pytauri-next inspect` (config and capabilities). The skill tells it to.
- It cannot see the window: describe what you see, or paste the errors of
  `pytauri-next dev` (the Python traceback is in the terminal, the frontend's in the
  web inspector).
