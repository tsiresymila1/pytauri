# AI Agents

PyTauri Next ships an **agent skill**: instructions that teach AI coding agents (Claude
Code, Claude.ai, and any agent that reads `SKILL.md` files) how to create, extend and
ship a PyTauri Next app: the project layout, commands, events, plugins, `app.toml`, the
CLI, packaging, and the mistakes to avoid. With it, an agent writes code that matches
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
app in Python to rename photos"* or *"add a settings page saved with the store plugin"*.

## What's inside

| File | Content |
|---|---|
| [`SKILL.md`](https://pytauri-next.vercel.app/skills/pytauri-next/SKILL.md) | the workflow: create, write commands, call them, plugins, dev, build, verify |
| `references/python-api.md` | commands, channels, events, background tasks, state |
| `references/plugins.md` | native plugins, store / sql / log / keyring, writing plugins |
| `references/config.md` | `app.toml`, capabilities, `[tool.pytauri-next]` |
| `references/distribute.md` | bundles per OS, icons, signing, updates, CI |
| `references/cli.md` | every `pytauri-next` command and flag |

The source lives in the repository, in
[`skills/pytauri-next/`](https://github.com/tsiresymila1/pytauri/tree/main/skills/pytauri-next).

## llms.txt

For agents and tools that read [`llms.txt`](https://llmstxt.org):
<https://pytauri-next.vercel.app/llms.txt>, a short index of this documentation.
