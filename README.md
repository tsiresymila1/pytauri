<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="120" alt="pytauri-next logo"></p>

# pytauri-next

> [!IMPORTANT]
> **PyTauri Next is now [Pywui](https://github.com/pywui/pywui).** New versions, issues and the documentation are there: [pywui.vercel.app](https://pywui.vercel.app). To move a project: `uvx pywui migrate`, or read [the guide](https://pywui.vercel.app/guide/migrate).

[![PyPI: pytauri-next-wheel](https://img.shields.io/pypi/v/pytauri-next-wheel?label=pytauri-next-wheel)](https://pypi.org/project/pytauri-next-wheel/)
[![PyPI: pytauri-next-cli](https://img.shields.io/pypi/v/pytauri-next-cli?label=pytauri-next-cli)](https://pypi.org/project/pytauri-next-cli/)
[![npm: pytauri-next](https://img.shields.io/npm/v/pytauri-next?label=npm%20pytauri-next)](https://www.npmjs.com/package/pytauri-next)
[![Python](https://img.shields.io/pypi/pyversions/pytauri-next-wheel)](https://pypi.org/project/pytauri-next-wheel/)
[![Desktop tests](https://github.com/tsiresymila1/pytauri/actions/workflows/desktop-test.yml/badge.svg)](https://github.com/tsiresymila1/pytauri/actions/workflows/desktop-test.yml)
[![Bundle e2e](https://github.com/tsiresymila1/pytauri/actions/workflows/bundle-e2e.yml/badge.svg)](https://github.com/tsiresymila1/pytauri/actions/workflows/bundle-e2e.yml)
[![Docs](https://img.shields.io/badge/docs-pytauri--next.vercel.app-blue)](https://pytauri-next.vercel.app/)

[Tauri] bindings for Python through [PyO3], with a CLI to create, run, test, bundle and ship apps, including Android and iOS.

pytauri-next is a community fork of [PyTauri](https://github.com/pytauri/pytauri) by Sean Wang ([WSH032](https://github.com/WSH032)). It is maintained at <https://github.com/tsiresymila1/pytauri>. Import names are unchanged (`import pytauri`, `use pytauri::...`); the packages are published under new names (see [Packages](#packages)).

Documentation: <https://pytauri-next.vercel.app/>

Source code: <https://github.com/tsiresymila1/pytauri/>

Upstream: <https://github.com/pytauri/pytauri/>

## Packages

| Package | Registry | What it is |
| --- | --- | --- |
| `pytauri-next` | PyPI | The Python API (`import pytauri`), with the native extension |
| `pytauri-next-wheel` | PyPI | Precompiled wheels: build apps without a Rust toolchain |
| `pytauri-next-cli` | PyPI | The `pytauri-next` command: new, dev, build, bundle, test, android, ios |
| `pytauri-next-core` | crates.io | Rust core: bindings between Tauri and Python |
| `pytauri-next` | crates.io | Rust crate for the Python API |
| `tauri-plugin-pytauri-next` | crates.io | Tauri plugin; permission id `pytauri-next:default` |

## Quick start

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/). No Rust toolchain is needed for desktop apps with the precompiled wheel.

```sh
uvx --from pytauri-next-cli pytauri-next new my-app -m npm -t vanilla-ts -y
cd my-app
npm install
uv sync
uv run pytauri-next dev      # hot reload: frontend and Python
uv run pytauri-next build    # wheel and bundles
```

A command written in Python, called from the frontend:

```python
from pydantic import BaseModel
from pytauri_wheel import Commands

commands = Commands()


class Person(BaseModel):
    name: str


@commands.command()
async def greet(body: Person) -> str:
    return f"Hello, {body.name}!"
```

```ts
import { greet } from "./client/apiClient";

const message = await greet({ name: "Ada" });
```

`src/client/apiClient.ts` is generated from the Python commands (`pytauri-next gen-ts`), so the TypeScript side is typed.

## CLI

```
pytauri-next new <name>        create a project (asks what is not given)
pytauri-next init              add a Python app to an existing frontend project
pytauri-next dev               run with the frontend dev server and hot reload
pytauri-next build             build the frontend, the wheel, then the bundles; `--smoke <driver>` runs an e2e driver on the .app (macOS)
pytauri-next bundle            make standalone bundles of the built app
pytauri-next add <plugin>      enable a built-in plugin and install its JavaScript API
pytauri-next remove <plugin>   disable a built-in plugin
pytauri-next gen-ts            generate the typed TypeScript client of the commands
pytauri-next test              run the app's pytest suite
pytauri-next icon <png>        generate the app icons from a square PNG
pytauri-next info              show the environment, packages and app config
pytauri-next inspect           show the app config as Tauri resolves it, and its capabilities
pytauri-next capability list   list the capabilities (windows and permissions)
pytauri-next capability new ID --window main --permission dialog:default
pytauri-next permission grant CAPABILITY PERMISSION   (or `revoke`)
pytauri-next plugin new NAME   create a Python plugin (a package with an entry point and commands)
pytauri-next completions zsh   print a completion script (bash, zsh, fish)
pytauri-next signer ...        generate keys and sign update payloads
pytauri-next android ...       Android: dev, run, build, keystore, wheel
pytauri-next ios ...           iPhone, on a Mac: dev, run, build
```

`pytauri-next new --fastapi` adds a FastAPI server inside the app; a new app has a sidebar on a computer and tabs on a phone, from the same page (Android and iPhone: see below).

## Testing

`pytauri_wheel.testing` provides pytest helpers, so commands can be tested without a window:

```python
# conftest.py
pytest_plugins = ["pytauri_wheel.testing"]

# provide your app's `Commands` instance, e.g. from your package:
# @pytest.fixture
# def commands():
#     from my_app import commands
#     return commands
```

```python
from pytauri_wheel.testing import invoke


def test_greet(commands):
    assert invoke(commands, "greet", {"name": "Ada"}) == "Hello, Ada!"
```

`invoke` calls the command the way the frontend does. `e2e_run` drives a bundled app with an end-to-end script (the same contract as the CI driver in `.github/e2e/drive.py`).

## Android (experimental)

An app without Rust (`app.toml`) runs on Android as it is, with CPython 3.14. Building it needs the Android SDK and Java, not Rust:

```sh
uv run pytauri-next android dev        # on a phone or emulator, with hot reload
uv run pytauri-next android run        # debug APK, installed and started
uv run pytauri-next android build      # signed release: AAB, or --apk
uv run pytauri-next plugin new my-tools --mobile    # a plugin with a side in Kotlin and in Swift
```

Python packages come from PyPI, from indexes of Android wheels, or are built from source. The camera,
sensors and any API of Android are reached with [Kotlin plugins](website/guide/android.md) called from
Python. See the [guide](website/guide/android.md). 

### iOS (new)

The same app runs on iPhones, with CPython 3.14. Building it needs a Mac and Xcode, not Rust:

```sh
uv run pytauri-next ios dev            # in the simulator or on an iPhone, with hot reload
uv run pytauri-next ios run            # built, installed and started
uv run pytauri-next ios build          # signed .ipa, for the App Store
```

See the [guide](website/guide/ios.md).

### Android apps with Rust

An app with Rust (`src-tauri`) brings its own Python root: `scripts/android/build-python.sh`
cross-compiles CPython, then `pytauri-next android build --python-root <dir>`
(see [`examples/android-spike`](examples/android-spike)).

## Examples

- [`examples/tauri-app`](examples/tauri-app): the basic app, with TypeScript types generated from the commands.
- [`examples/tauri-app-wheel`](examples/tauri-app-wheel): the same app built from the precompiled wheel, no Rust compiler.
- [`examples/video-downloader`](examples/video-downloader): a small app with a Python backend.
- [`examples/nicegui-app`](examples/nicegui-app): NiceGUI inside a Tauri window.
- [`examples/showcase`](examples/showcase): several features together.
- [`examples/phone`](examples/phone): the gyroscope and the camera of Android, from Python.
- [`examples/android-spike`](examples/android-spike): the Android spike (Python embedded in the APK).

## Development

```sh
uv sync                                        # Python environment of the workspace
uv run pytest python/pytauri-next-cli/tests    # CLI tests
uv run pytest python/pytauri-wheel/tests       # wheel and testing helpers
cargo check --workspace                        # Rust crates
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

pytauri-next builds on [PyTauri](https://github.com/pytauri/pytauri) by Sean Wang ([WSH032](https://github.com/WSH032)) and its contributors. PyTauri is a project that aims to provide Python bindings for [Tauri], a cross-platform webview GUI library. `Tauri` is a trademark of the Tauri Program within the Commons Conservancy and neither PyTauri nor pytauri-next is officially endorsed or supported by them. Both are independent, community-driven efforts. They claim no ownership or affiliation with the Tauri Program.

## License

This project is licensed under the terms of the *Apache License 2.0*. See [LICENSE](LICENSE).

[Tauri]: https://tauri.app
[PyO3]: https://pyo3.rs
