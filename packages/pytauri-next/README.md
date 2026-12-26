# pytauri-next

The frontend API of [pytauri-next](https://pytauri-next.vercel.app) apps: desktop apps
with Python and a web frontend.

```ts
import { pyInvoke, Channel, listen } from "pytauri-next";
import { getCurrentWindow } from "pytauri-next/window";
import { open } from "pytauri-next/dialog";

const greeting = await pyInvoke<string>("greet", { name: "Ada" });
await listen<{ time: string }>("tick", (e) => console.log(e.payload.time));
```

| Import | Contains |
|---|---|
| `pytauri-next` | `pyInvoke`, `pyInvokeBinary` (a `bytes` answer as a `Uint8Array`), `Channel`, `invoke`, `listen`, `once`, `emit`, `emitTo` |
| `pytauri-next/<module>` | `core`, `event`, `app`, `window`, `webview`, `webviewWindow`, `path`, `menu`, `tray`, `image`, `dpi` |
| `pytauri-next/screen` | on a phone: `setBars` (the color of the system bars), `setFullscreen`, `setOrientation` |
| `pytauri-next/<plugin>` | the built-in plugins: `dialog`, `notification`, `fs`, `opener`, `clipboard-manager`, `http`, `shell`, `os`, `process`, `updater`, `autostart`, `deep-link`, `global-shortcut`, `window-state`, `positioner`, `upload`, `websocket` |

The versions of the plugin APIs match the plugins built into `pytauri-next-wheel`.
