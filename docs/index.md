---
template: home.html
title: Build desktop apps with Python
hide:
  - navigation
  - toc
---

# Why PyTauri Next?

<div class="grid cards" markdown>

-   :material-language-python:{ .lg .middle } **Python all the way**

    ---

    Commands, background tasks, state and plugins are plain async Python, typed with
    Pydantic. Install with `pip`, no Rust toolchain needed.

    [:octicons-arrow-right-24: Calling Python](develop/calling-python.md)

-   :material-feather:{ .lg .middle } **Small and fast**

    ---

    Uses the system webview (WebView2, WKWebView, WebKitGTK) and calls Python
    in-process: no browser engine to ship, no HTTP server, no subprocess.

    [:octicons-arrow-right-24: Concepts](usage/concepts/index.md)

-   :material-react:{ .lg .middle } **Any frontend**

    ---

    `pytauri-next new` scaffolds Vite with vanilla, React, Vue, Svelte, Solid or Preact,
    in TypeScript or JavaScript, with npm, pnpm, yarn or bun, wired to Python with
    commands, channels and events.

    [:octicons-arrow-right-24: Create a project](start/create-project.md)

-   :material-fire:{ .lg .middle } **Hot reload**

    ---

    `pytauri-next dev` reloads your Python commands in the running app on save, while
    Vite HMR reloads the frontend. Windows and UI state are kept.

    [:octicons-arrow-right-24: CLI reference](reference/cli.md)

-   :material-puzzle:{ .lg .middle } **Plugins**

    ---

    Enable built-in plugins (dialog, notification, fs, shell, updater...) with one line
    of `app.toml`, or write Python plugins, like the Store and SQLite ones.

    [:octicons-arrow-right-24: Built-in plugins](develop/plugins.md)

-   :material-package-variant-closed:{ .lg .middle } **Ship it**

    ---

    `pytauri-next build` turns your app into a `.dmg`, a `.deb`, an AppImage or a Windows
    installer, with an embedded Python. Or publish it to PyPI as a regular wheel.

    [:octicons-arrow-right-24: Distribute](distribute/index.md)

</div>

## A taste

=== "Python"

    ```python
    from pydantic import BaseModel
    from pytauri import Commands

    commands = Commands()


    class Person(BaseModel):
        name: str


    @commands.command()
    async def greet(body: Person) -> str:
        return f"Hello, {body.name}! You've been greeted from Python!"
    ```

=== "TypeScript"

    ```ts
    import { pyInvoke } from "tauri-plugin-pytauri-next-api";

    const message = await pyInvoke<string>("greet", { name: "World" });
    ```

## Credits

PyTauri Next is a community-maintained fork of [pytauri](https://github.com/pytauri/pytauri)
by Sean Wang (WSH032).
