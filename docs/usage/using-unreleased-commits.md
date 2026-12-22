# Using Unreleased Commits

All PyTauri Next packages support installation from the [Git repository](https://github.com/tsiresymila1/pytauri) via branch, commit `SHA`, or PR (pull request).

## Install Rust crate from source

> ref: <https://doc.rust-lang.org/cargo/reference/overriding-dependencies.html#the-patch-section>

Append this to your `Cargo.toml` file:

```toml
[patch.crates-io]
pytauri-next = { git = "https://github.com/tsiresymila1/pytauri.git", branch = "main" }
pytauri-next-core = { git = "https://github.com/tsiresymila1/pytauri.git", branch = "main" }
tauri-plugin-pytauri-next = { git = "https://github.com/tsiresymila1/pytauri.git", branch = "main" }
# other PyTauri Next crates which you need, e.g. `pytauri-next-pyo3-utils` ...
```

The keys are the crates.io package names (`pytauri-next`, ...), not the renamed dependency names (`pytauri`, ...) of your `[dependencies]`.
This will force all your dependencies to use these crates from Git instead of `crates.io`.

## Install Python package from source

> ref: <https://docs.astral.sh/uv/concepts/projects/dependencies/#dependency-sources>

Append this to your `pyproject.toml` file:

```toml
[tool.uv.sources]
pytauri-next = { git = "https://github.com/tsiresymila1/pytauri.git", branch = "main", subdirectory = "python/pytauri" }
pytauri-next-wheel = { git = "https://github.com/tsiresymila1/pytauri.git", branch = "main", subdirectory = "python/pytauri-wheel" }
pytauri-next-cli = { git = "https://github.com/tsiresymila1/pytauri.git", branch = "main", subdirectory = "python/pytauri-next-cli" }
# only the packages which you need ...
```

!!! warning
    `pytauri-next-wheel` built from source compiles its Rust extension module, so it needs the [Rust prerequisites](tutorial/index.md).

!!! tip
    You can check the `[tool.uv.workspace]` section in [pyproject.toml] to find the `subdirectory` for each package.

    [pyproject.toml]: https://github.com/tsiresymila1/pytauri/blob/main/pyproject.toml

## Install JS package from source

> Inspired by: <https://vite.dev/guide/#using-unreleased-commits>

Thanks to <https://pkg.pr.new/>, you can install JS package from specific branch, commit `SHA`, or PR with:

```bash
# or pnpm, yarn, bun, whatever
npm i https://pkg.pr.new/tauri-plugin-pytauri-next-api@main
```

!!! tip
    To replace the `tauri-plugin-pytauri-next-api` version used by dependencies transitively, you should use [npm overrides] or [pnpm overrides].

    [npm overrides]: https://docs.npmjs.com/cli/v11/configuring-npm/package-json#overrides
    [pnpm overrides]: https://pnpm.io/settings#overrides
