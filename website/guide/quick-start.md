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
| `--fastapi` | add a FastAPI server inside the app (`server.py`: FastAPI on 127.0.0.1, with a token per run) |
| `-y`, `--yes` | do not ask, use the defaults |
| `-f`, `--force` | overwrite a non-empty directory |

The project name must be lowercase letters, digits and `-` (e.g. `my-app`) and must not
be a module of Python's standard library; the Python package is the same name with `_`
(`my_app`). A second argument creates it elsewhere than `./my-app`.

::: tip Already have a frontend?
Run `pytauri-next init` in it: it adds the Python app to your existing project (see the
[CLI reference](../reference/cli.md#init)).
:::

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

This starts the Vite dev server, waits for it, then opens your app window. The same project runs on a
[phone](android.md): `uv run pytauri-next go` with [PyTauri Go](android-go.md), `android dev`, or [`ios dev`](ios.md) on a Mac.

![The new app: a sidebar on a computer, tabs at the bottom on an iPhone](/new-app.png)

Now edit and save:

| You change | What happens |
|---|---|
| a frontend file (`src/App.tsx`...) | Vite updates the page, the app keeps running |
| a `.py` file (e.g. the `greet` command) | the code is reloaded **inside the running app** |
| `app.toml` or `capabilities/` | the app restarts |

If a reload fails (a syntax error...), the previous code keeps running: fix it and save
again. `pytauri-next dev --cold` restarts the app on every `.py` change instead, which is
needed when you change `main()` itself. All options: [CLI reference](../reference/cli.md#dev).

## One page, two shapes

The new app looks like an app of the system it runs on, with the same page and the same Python code:

| | Computer | Phone |
|---|---|---|
| Pages | a sidebar | tabs at the bottom |
| Controls | small, for the mouse | 48 px high, for a finger |
| Changing page | Ctrl+1, Ctrl+2... (Cmd on a Mac) | the Back button of Android |

Both follow the dark mode of the system. Three files of `src/` do it:

- `shell.ts`: the list of the pages. Add yours there, then show it in `App`.
- `style.css` (or `index.css`, `app.css`: it depends on the template): the colors are at the top, and
  `@media (max-width: 600px)` is the shape of the phone. A narrow window has it too: try it without a phone.
- `App.tsx` (`App.vue`, `main.ts`...): what the pages show.

For a detail of one system, write `[data-platform="ios"]` in the CSS (or `android`, `macos`, `windows`, `linux`).

## What the demo shows

The tasks are kept by Python, in a [store](store.md). The template also demonstrates the three ways Python and the frontend talk to each other:

| Direction | Python | Frontend |
|---|---|---|
| frontend → Python | `@commands.command()` | `pyInvoke("greet", { name })` |
| Python → frontend, streaming | `channel.send_model(...)` in a command | `pyInvoke("count", new Channel(cb))` |
| Python → frontend, events | `Emitter.emit(app_handle, "tick", model)` | `listen("tick", cb)` |

Continue with the [project structure](project-structure.md), then
[commands](commands.md).

## Build and ship

```bash
uv run pytauri-next build
```

It builds the frontend, the Python wheel (`target/wheels/`), then the installable app of
the OS you run it on (`target/bundle/`): `.app` and `.dmg` on macOS, `.deb` and AppImage
on Linux, an `.exe` and its installer on Windows. See [Distribute](../distribute/index.md).

