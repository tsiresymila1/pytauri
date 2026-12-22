# Prerequisites

!!! info "Python only? You don't need this section"
    The recommended path is Python only: [`pytauri-next-wheel`](../pytauri-wheel/index.md) ships the native runtime precompiled, and the `pytauri-next` CLI creates, runs and bundles the app.
    See [Create a Project](../../start/create-project.md).

    This **Advanced (Rust)** section is for apps that need their own Rust code or Rust plugins: you write a Rust app (in `src-tauri/`, with the `tauri` crate and `cargo tauri`) and embed Python in it with the `pytauri-next` crate.

---

## Platforms

Windows, Linux and macOS. The test suite runs in CI on Ubuntu, Windows and macOS.

## Python

We support all Python versions that are currently in their lifecycle[^requires-python]. The `pytauri-next` package and crates currently support `>= 3.9` (`pytauri-next-wheel` requires `>= 3.10`).

<https://www.python.org/downloads/>

!!! warning
    For linux development, [you need to ensure that your Python installation contains a shared library](https://pyo3.rs/v0.23.3/index.html#using-python-from-rust).

    To install the Python shared library on Ubuntu: `#!bash sudo apt install python3-dev`.

    To install the Python shared library on RPM based distributions (e.g. Fedora, Red Hat, SuSE), install the `python3-devel` package.

[^requires-python]:
    We typically (though sometimes earlier) drop support for a Python version in the next minor release after it reaches end-of-life.

## Rust

The *latest*[^msrv] stable version.

<https://www.rust-lang.org/tools/install>

!!! tip "for python developers"
    You can upgrade your existing Rust version by running `#!bash rustup update stable`.

[^msrv]:
    We may bump the [MSRV](https://rust-lang.github.io/rfcs/2495-min-rust-version.html) in minor/patch releases.

## System Dependencies

The Rust app is built with the `tauri` crate, so you need its system dependencies (C compiler, WebView development libraries, ...):

- <https://tauri.app/start/prerequisites/#system-dependencies>
