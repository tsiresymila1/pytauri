# Quick Start

`pytauri-next new` scaffolds a complete app: a [Vite](https://vite.dev) frontend and a
Python package, already wired together.

## Scaffold

```bash
uvx pytauri-next-cli new        # or: pipx run pytauri-next-cli new
```

It asks, with arrow keys and Enter:

```text
? Project name pytauri-app
? Identifier com.pytauri-app.app
? Choose your package manager  (Use arrow keys)
 » npm
   pnpm
   yarn
   bun
? Choose your UI template
 » Vanilla
   React
   Vue
   Svelte
   Solid
   Preact
? Choose your UI flavor
 » TypeScript
   JavaScript
```

Or give everything as options (nothing is asked for what is given; `-y` takes the
defaults for the rest):

```bash
uvx pytauri-next-cli new my-app --manager pnpm --template react-ts --identifier com.example.my-app
```

| Option | Values |
|---|---|
| `-m`, `--manager` | `npm`, `pnpm`, `yarn`, `bun` |
| `-t`, `--template` | `vanilla`, `react`, `vue`, `svelte`, `solid`, `preact` (JavaScript), each with a `-ts` variant (TypeScript) |
| `--identifier` | reverse domain name, e.g. `com.example.my-app` (default `com.<name>.app`) |
| `--fastapi` | add a FastAPI server inside the app (`server.py`, see [Background Tasks](../develop/background.md)) |
| `-y`, `--yes` | do not ask, use the defaults |
| `-f`, `--force` | overwrite a non-empty directory |

The project name must be lowercase letters, digits and `-` (e.g. `my-app`) and must not
be a module of Python's standard library; the Python package is the same name with `_`
(`my_app`). A second argument creates it elsewhere than `./my-app`.

!!! tip "Already have a frontend?"
    Run `pytauri-next init` in it: it adds the Python app to your existing project (see the
    [CLI reference](../reference/cli.md#init)).

## Install

```bash
cd my-app
npm install     # or pnpm install / yarn / bun install
uv sync         # .venv with pytauri-next, pytauri-next-wheel and pytauri-next-cli
```

## Run

```bash
uv run pytauri-next dev
```

This starts the Vite dev server, waits for it, then opens your app window.

<figure markdown>
  ![The scaffolded app](../assets/icon.png){ width="96" }
  <figcaption>The default app icon. Generate yours with <code>pytauri-next icon my-logo.png</code>.</figcaption>
</figure>

Now edit and save:

| You change | What happens |
|---|---|
| a frontend file (`src/App.tsx`...) | Vite updates the page, the app keeps running |
| a `.py` file (e.g. the `greet` command) | the code is reloaded **inside the running app** |
| `app.toml` or `capabilities/` | the app restarts |

If a reload fails (a syntax error...), the previous code keeps running: fix it and save
again. `pytauri-next dev --cold` restarts the app on every `.py` change instead, which is
needed when you change `main()` itself. All options: [CLI reference](../reference/cli.md#dev).

## What the demo shows

The template demonstrates the three ways Python and the frontend talk to each other:

| Direction | Python | Frontend |
|---|---|---|
| frontend → Python | `@commands.command()` | `pyInvoke("greet", { name })` |
| Python → frontend, streaming | `channel.send_model(...)` in a command | `pyInvoke("count", new Channel(cb))` |
| Python → frontend, events | `Emitter.emit(app_handle, "tick", model)` | `listen("tick", cb)` |

Continue with the [project structure](project-structure.md), then
[commands](../develop/calling-python.md).

## Build and ship

```bash
uv run pytauri-next build
```

It builds the frontend, the Python wheel (`target/wheels/`), then the installable app of
the OS you run it on (`target/bundle/`): `.app` and `.dmg` on macOS, `.deb` and AppImage
on Linux, an `.exe` and its installer on Windows. See [Distribute](../distribute/index.md).
