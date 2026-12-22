# Getting Started

!!! tip "Python only?"
    If you don't need your own Rust code, use `pytauri-next new` instead: it creates the project, `pytauri-next dev` runs it with hot reload and `pytauri-next build` bundles it, without Rust.
    See [Create a Project](../../start/create-project.md).

    **The rest of this section builds the same kind of app by hand, as a Rust app that embeds Python.** It is also a good way to understand all the details of PyTauri Next.

---

Before starting the tutorial, we recommend installing the following tools. We will use these tools throughout the tutorial.

- [create-tauri-app](https://github.com/tauri-apps/create-tauri-app): `v4.5.9`
- [uv](https://github.com/astral-sh/uv): `v0.5.11`
- [tauri-cli](https://www.npmjs.com/package/@tauri-apps/cli): `v2.1.0`

!!! note
    The specified versions above are the ones used when writing this tutorial. You can use other versions, but the usage might differ from the examples in this tutorial.

## Full Example

<https://github.com/tsiresymila1/pytauri/tree/main/examples/tauri-app>

## Create the Rust app

ref: <https://tauri.app/start/create-project/#using-create-tauri-app>

!!! note
    In this tutorial, we will use [pnpm](https://pnpm.io/) to manage the frontend.

    However, PyTauri Next does not have any opinion on which frontend framework you use. You can even serve the frontend resources via a server using a URL.

```console
pnpm create tauri-app

? Project name (tauri-app) ›
? Identifier (com.tauri-app.app) ›
? Choose which language to use for your frontend ›
    ❯ TypeScript / JavaScript  (pnpm, yarn, npm, deno, bun)
? Choose your package manager ›
    ❯ pnpm
? Choose your UI template ›
    ❯ Vanilla
? Choose your UI flavor ›
    ❯ TypeScript
```

You will get the following directory structure:

```tree
└── tauri-app
    ├── README.md
    ├── index.html
    ├── package.json
    ├── src
    │   ├── assets
    │   ├── main.ts
    │   └── styles.css
    ├── src-tauri
    │   ├── Cargo.toml
    │   ├── build.rs
    │   ├── capabilities
    │   ├── icons
    │   ├── src
    │   └── tauri.conf.json
    ├── tsconfig.json
    └── vite.config.ts
```

- `/tauri-app`: for the frontend
- `/tauri-app/src-tauri`: for the Rust and Python backend

## Launch the app

```bash
cd tauri-app
pnpm install  # (1)!
pnpm tauri dev  # (2)!
```

1. This command will install `tauri-cli`
2. use `tauri-cli` to start the app

!!! info
    The first run will take some time to compile the dependencies, subsequent launches will be much faster.

When a window with web content appears, the Rust app works.

## Next Steps

Next, we will embed Python in this app with the `pytauri-next` crate.
