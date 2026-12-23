# Tray & Menus

The tray icon, the menu bar and their events are created in Python, in the `setup` of
[`run`](background.md): it runs when the app starts, once its windows exist.

## Tray icon

```python title="src-python/my_app/__init__.py"
from pytauri import Manager
from pytauri.menu import Menu, MenuEvent, MenuItem, PredefinedMenuItem
from pytauri.tray import MouseButton, TrayIcon, TrayIconEvent, TrayIconEventType
from pytauri_wheel import AppHandle, Commands, run

commands = Commands()


def setup(app_handle: AppHandle) -> None:
    window = Manager.get_webview_window(app_handle, "main")
    assert window is not None

    tray = TrayIcon(app_handle)
    tray.set_icon(app_handle.default_window_icon())  # the app icon
    tray.set_tooltip("My App")
    tray.set_menu(
        Menu.with_items(
            app_handle,
            (
                MenuItem.with_id(app_handle, "show", "Show", True),
                PredefinedMenuItem.separator(app_handle),
                MenuItem.with_id(app_handle, "quit", "Quit", True),
            ),
        )
    )

    def on_menu(app_handle: AppHandle, event: MenuEvent) -> None:
        if event == "show":  # the id of the clicked item
            window.show()
            window.set_focus()
        elif event == "quit":
            app_handle.exit(0)

    def on_tray(tray: TrayIcon, event: TrayIconEventType) -> None:
        if isinstance(event, TrayIconEvent.Click) and event.button == MouseButton.Left:
            window.show()
            window.set_focus()

    tray.on_menu_event(on_menu)
    tray.on_tray_icon_event(on_tray)


def main() -> int:
    return run(commands, setup=setup)
```

`MenuItem.with_id(app_handle, id, text, enabled, accelerator=None)`: the `id` is what
the event handler receives. On Linux, the tray shows its menu on any click and sends
no click events.

### Keep running in the tray

Closing the window then hides it; the app quits from the tray menu
(`app_handle.exit(0)`):

```python
from pytauri import WindowEvent, WindowEventType


def setup(app_handle: AppHandle) -> None:
    window = Manager.get_webview_window(app_handle, "main")
    assert window is not None

    def on_window(event: WindowEventType) -> None:
        if isinstance(event, WindowEvent.CloseRequested):
            event.api.prevent_close()
            window.hide()

    window.on_window_event(on_window)
    # ... the tray icon above
```

## Menu bar

`Menu.default` is the usual menu of the platform (app, Edit with copy/paste, Window...);
append your own submenus to it:

```python
from pytauri.menu import Menu, MenuItem, Submenu


def setup(app_handle: AppHandle) -> None:
    menu = Menu.default(app_handle)
    menu.append(
        Submenu.with_items(
            app_handle,
            "Tools",
            True,
            (MenuItem.with_id(app_handle, "export", "Export…", True, "CmdOrCtrl+E"),),
        )
    )
    menu.set_as_app_menu()
    app_handle.on_menu_event(on_menu)  # (app_handle, item id), like the tray's
```

Other items: `CheckMenuItem` (a checkbox), `IconMenuItem`, `PredefinedMenuItem`
(`copy`, `paste`, `quit`, `about`...). The full API: the
`pytauri.menu` and `pytauri.tray` modules in the Python API reference.

## From the frontend

The same objects exist in JavaScript (`pytauri-next/tray`, `pytauri-next/menu`), e.g.
for a menu that depends on the page:

```ts
import { Menu } from "pytauri-next/menu";

const menu = await Menu.new({
  items: [{ id: "reload", text: "Reload", action: () => location.reload() }],
});
await menu.popup(); // context menu at the cursor
```
