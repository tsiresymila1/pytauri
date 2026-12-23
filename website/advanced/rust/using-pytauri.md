# Using PyTauri Next

::: info
The dependency versions specified in the following tutorial are the versions at the time of writing. There may be newer versions available when you use it.
:::

## Create venv

Create a virtual environment using `uv`:

```bash
uv venv --python-preference only-system
```

::: warning
`--python-preference only-system` is necessary. Using `uv`'s managed Python may result in not finding dynamic libraries.
:::

activate the virtual environment:

:::tabs
== bash
```bash
source .venv/bin/activate
```
== powershell
```powershell
.venv\Scripts\Activate.ps1
```
:::

## Init pyproject

Create the `src-tauri/python/tauri_app` folder to store Python code, and add the following file:

ref: <https://packaging.python.org/en/latest/guides/writing-pyproject-toml/>

```toml [src-tauri/pyproject.toml] hl_lines="8 9"
[project]
name = "tauri-app"
version = "0.1.0"
description = "Add your description here"
requires-python = ">=3.9"
dependencies = ["pytauri-next == 0.9.*"]

[project.entry-points.pytauri]
ext_mod = "tauri_app.ext_mod"

[build-system]
requires = ["setuptools >= 80"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages]
find = { where = ["python"] }
```

1. your python package name.
2. The PyPI package `pytauri-next` provides the `pytauri`, `pytauri_plugins` and `pytauri_utils` modules. Keep its minor version the same as the `pytauri-next` crate below. This is the version at the time of writing this tutorial; there may be a newer one when you use it.
3. the folder where your python code is stored, i.e., `src-tauri/python`.

::: tip
Note the highlighted `project.entry-points`. We will explain its specific meaning when building the Wheel. For now, let's continue with the tutorial.
:::

## Install your project

Use `uv` to install your Python package in [editable mode](https://setuptools.pypa.io/en/latest/userguide/development_mode.html):

```bash
uv pip install -e src-tauri
```

Add following code:

```python [src-tauri/python/tauri_app/__init__.py]
"""The tauri-app."""

from pytauri import (
    builder_factory,
    context_factory,
)


def main() -> int:
    """Run the tauri-app."""
    app = builder_factory().build(
        context=context_factory(),
        invoke_handler=None,  # TODO
    )
    exit_code = app.run_return()
    return exit_code
```

```python [src-tauri/python/tauri_app/__main__.py]
"""The main entry point for the app."""

import sys
from multiprocessing import freeze_support

from tauri_app import main

# - If you don't use `multiprocessing`, you can remove this line.
# - If you do use `multiprocessing` but without this line,
#   you will get endless spawn loop of your application process.
#   See: <https://pyinstaller.org/en/v6.11.1/common-issues-and-pitfalls.html#multi-processing>.
freeze_support()

sys.exit(main())
```

## Run Python from Rust

Add following dependencies to `Cargo.toml`:

ref: <https://doc.rust-lang.org/cargo/reference/cargo-targets.html#binaries>

```toml [src-tauri/Cargo.toml]
# ...

[[bin]]
# the same as the package name
name = "tauri-app"
path = "src/main.rs"
required-features = ["pytauri/standalone"]

[dependencies]
# ...
pytauri = { package = "pytauri-next", version = "0.9" }
pyo3 = { version = "0.29" }
```

1. The crate is published on crates.io as `pytauri-next`; `package = "pytauri-next"` keeps the dependency (and library) name `pytauri`, so you write `use pytauri::...` and `pytauri/<feature>`. This is the version at the time of writing this tutorial; there may be a newer one when you use it.
2. Use the same `pyo3` version as the `pytauri-next` crate.

Also, enable the `pytauri/standalone` feature when `tauri-cli` builds the app:

```json [src-tauri/tauri.conf.json]
{
    "build": {
        "features": ["pytauri/standalone"]
    }
}
```

::: warning
If you do not enable `required-features` in `tauri-cli`, [cargo will silently skip building your `main.rs` executable file](https://github.com/rust-lang/cargo/issues/4663).
:::

Change following rust code:

```rust [src-tauri/src/lib.rs]
use pyo3::prelude::*;

// Learn more about Rust commands at https://tauri.app/develop/calling-rust/
#[tauri::command]
fn greet(name: &str) -> String {
    format!("Hello, {}! You've been greeted from Rust!", name)
}

pub fn tauri_generate_context() -> tauri::Context {
    tauri::generate_context!()
}

#[pymodule(gil_used = false)]
#[pyo3(name = "ext_mod")]
pub mod ext_mod {
    use super::*;

    #[pymodule_init]
    fn init(module: &Bound<'_, PyModule>) -> PyResult<()> {
        pytauri::pymodule_export(
            module,
            // i.e., `context_factory` function of python binding
            |_args, _kwargs| Ok(tauri_generate_context()),
            // i.e., `builder_factory` function of python binding
            |_args, _kwargs| {
                let builder = tauri::Builder::default()
                    .plugin(tauri_plugin_opener::init())
                    .invoke_handler(tauri::generate_handler![greet]);
                Ok(builder)
            },
        )
    }
}
```

```rust [src-tauri/src/main.rs]
// Prevents additional console window on Windows in release, DO NOT REMOVE!!
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{convert::Infallible, env::var, error::Error, path::PathBuf};

use pyo3::wrap_pymodule;
use pytauri::standalone::{
    dunce::simplified, PythonInterpreterBuilder, PythonInterpreterEnv, PythonScript,
};
use tauri::utils::platform::resource_dir;

use tauri_app_lib::{ext_mod, tauri_generate_context};

fn main() -> Result<Infallible, Box<dyn Error>> {
    let py_env = if cfg!(dev) {
        // `cfg(dev)` is set by `tauri-build` in `build.rs`, which means running with `tauri dev`,
        // see: <https://github.com/tauri-apps/tauri/pull/8937>.

        let venv_dir = var("VIRTUAL_ENV").map_err(|err| {
            format!(
                "The app is running in tauri dev mode, \
                please activate the python virtual environment first \
                or set the `VIRTUAL_ENV` environment variable: {err}",
            )
        })?;
        PythonInterpreterEnv::Venv(PathBuf::from(venv_dir).into())
    } else {
        // embedded Python, i.e., bundle mode with `tauri build`.

        let context = tauri_generate_context();
        let resource_dir = resource_dir(context.package_info(), &tauri::Env::default())
            .map_err(|err| format!("failed to get resource dir: {err}"))?;
        // 👉 Remove the UNC prefix `\\?\`, Python ecosystems don't like it.
        let resource_dir = simplified(&resource_dir).to_owned();

        // 👉 When bundled as a standalone App, we will put python in the resource directory
        PythonInterpreterEnv::Standalone(resource_dir.into())
    };

    // 👉 Equivalent to `python -m tauri_app`,
    // i.e, run the `src-tauri/python/tauri_app/__main__.py`
    let py_script = PythonScript::Module("tauri_app".into());

    // 👉 `ext_mod` is your extension module, we export it from memory,
    // so you don't need to compile it into a binary file (.pyd/.so).
    let builder =
        PythonInterpreterBuilder::new(py_env, py_script, |py| wrap_pymodule!(ext_mod)(py));
    let interpreter = builder.build()?;

    let exit_code = interpreter.run();
    std::process::exit(exit_code);
}
```

## Launch the app in dev mode

The `tauri-cli` has the ability to watch code changes and hot reload. Before starting, we need to add the following file to tell `tauri-cli` to ignore the python bytecode:

ref: <https://tauri.app/develop/#reacting-to-source-code-changes>

```gitignore [src-tauri/.taurignore]
__pycache__
```

Also, we need tell `vite` to ignore `.venv`:

```ts [vite.config.ts]
import { defineConfig } from "vite";

// https://vitejs.dev/config/
export default defineConfig(async () => ({
  // ...
  server: {
    watch: {
      // 3. tell vite to ignore watching `src-tauri`
      ignored: ["**/src-tauri/**", "**/.venv/**"],
    },
  },
}));
```

Run `pnpm tauri dev`, and after recompiling, you will see a window similar to the previous step.

Try modifying the Python code, and you will notice that the Python code is quickly reloaded **without needing to recompile the Rust code**.

::: tip
The `pytauri-next dev` command of the Python-only path gives the same hot reload without any of this setup: see [`pytauri-next dev`](../../reference/cli.md#dev).
:::

## Next Steps

Next, we will call Python from the frontend, then package the app.

