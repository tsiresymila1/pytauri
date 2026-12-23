# Multiple Windows

## Declare them in `app.toml`

Every `[[app.windows]]` table is a window, opened when the app starts. `label` names
it (the first window is `main` by default); `url` is the page it shows.

```toml
[[app.windows]]
label = "main"
title = "My App"

[[app.windows]]
label = "settings"
title = "Settings"
url = "index.html#settings"
visible = false   # hidden until shown
```

## Create one from Python

In a command, a background task or `setup`:

```python
from pytauri import Manager, WebviewUrl
from pytauri.webview import WebviewWindowBuilder


@commands.command()
async def open_settings(app_handle: AppHandle) -> None:
    window = Manager.get_webview_window(app_handle, "settings")
    if window is None:
        window = WebviewWindowBuilder.build(
            app_handle,
            "settings",
            WebviewUrl.App("index.html#settings"),
            title="Settings",
            inner_size=(480.0, 360.0),
        )
    window.show()
    window.set_focus()
```

`Manager.webview_windows(app_handle)` lists the open windows by label; a window has
`show()`, `hide()`, `close()`, `set_focus()`, `set_title()`...

## Create one from the frontend

```ts
import { WebviewWindow } from "pytauri-next/webviewWindow";

new WebviewWindow("settings", { url: "index.html#settings", title: "Settings" });
```

This needs the `core:webview:allow-create-webview-window` permission in a capability.

## Let the new window call Python

!!! warning
    A capability lists the windows it applies to. The default one of a new app only has
    `main`: the calls to Python of any other window are refused.

```toml
# capabilities/default.toml
identifier = "default"
windows = ["main", "settings"]   # or ["*"] for every window
permissions = ["core:default", "pytauri-next:default"]
```

## One frontend, several views

Every window loads the same frontend: pick the view from the URL or the window label.

```ts
import { getCurrentWindow } from "pytauri-next/window";

const view = location.hash === "#settings" ? "settings" : "main";
// or: getCurrentWindow().label
```

## Talk between windows

Send an event to one window only, from Python or from another window:

```python
from pytauri import Emitter, EventTarget

Emitter.emit_to(app_handle, EventTarget.WebviewWindow("settings"), "theme", Theme(dark=True))
```

```ts
import { emitTo } from "pytauri-next";

await emitTo("main", "theme", { dark: true });
```

`Emitter.emit` and `emit()` reach every window.
