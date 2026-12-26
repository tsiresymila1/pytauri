---
outline: [2, 3]
---

# pytauri.ffi.tray

[tauri::tray](https://docs.rs/tauri/latest/tauri/tray/index.html)

## MouseButton <Badge type="info" text="class" /> {#pytauri-ffi-tray-mousebutton}

```python
class MouseButton
```

**Bases:** `Enum`

[tauri::tray::MouseButton](https://docs.rs/tauri/latest/tauri/tray/enum.MouseButton.html)

::: warning
See [`pytauri.ffi.menu.NativeIcon`](/reference/python/pytauri.ffi.menu#pytauri-ffi-menu-nativeicon).
:::


### Left <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-mousebutton-left}

```python
Left = auto()
```

### Right <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-mousebutton-right}

```python
Right = auto()
```

### Middle <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-mousebutton-middle}

```python
Middle = auto()
```

## MouseButtonState <Badge type="info" text="class" /> {#pytauri-ffi-tray-mousebuttonstate}

```python
class MouseButtonState
```

**Bases:** `Enum`

[tauri::tray::MouseButtonState](https://docs.rs/tauri/latest/tauri/tray/enum.MouseButtonState.html)

::: warning
See [`pytauri.ffi.menu.NativeIcon`](/reference/python/pytauri.ffi.menu#pytauri-ffi-menu-nativeicon).
:::


### Up <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-mousebuttonstate-up}

```python
Up = auto()
```

### Down <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-mousebuttonstate-down}

```python
Down = auto()
```

## TrayIcon <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayicon}

```python
class TrayIcon
```

[tauri::tray::TrayIcon](https://docs.rs/tauri/latest/tauri/tray/struct.TrayIcon.html)

### with_id <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-tray-trayicon-with_id}

```python
def with_id(manager: ImplManager, id: TrayIconId, /) -> TrayIcon
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-app_handle}

```python
def app_handle() -> AppHandle
```

### on_menu_event <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-on_menu_event}

```python
def on_menu_event(handler: Callable[[AppHandle, MenuEvent], None], /) -> None
```

This is an alias for [`pytauri.ffi.AppHandle.on_menu_event`](/reference/python/pytauri.ffi#pytauri-ffi-apphandle-on_menu_event).

### on_tray_icon_event <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-on_tray_icon_event}

```python
def on_tray_icon_event(handler: Callable[[Self, TrayIconEventType], None], /) -> None
```

Set a handler for this tray icon events.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### id <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-id}

```python
def id() -> TrayIconId
```

### set_icon <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_icon}

```python
def set_icon(icon: Optional[Image], /) -> None
```

### set_menu <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_menu}

```python
def set_menu(menu: Optional[ImplContextMenu], /) -> None
```

### set_tooltip <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_tooltip}

```python
def set_tooltip(tooltip: Optional[str], /) -> None
```

### set_title <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_title}

```python
def set_title(title: Optional[str], /) -> None
```

### set_visible <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_visible}

```python
def set_visible(visible: bool, /) -> None
```

### set_temp_dir_path <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_temp_dir_path}

```python
def set_temp_dir_path(path: Optional[Pyo3PathFrom], /) -> None
```

### set_icon_as_template <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_icon_as_template}

```python
def set_icon_as_template(is_template: bool, /) -> None
```

### set_show_menu_on_left_click <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-set_show_menu_on_left_click}

```python
def set_show_menu_on_left_click(enable: bool, /) -> None
```

### rect <Badge type="info" text="method" /> {#pytauri-ffi-tray-trayicon-rect}

```python
def rect() -> Optional[Rect]
```

## TrayIconEvent <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayiconevent}

```python
class TrayIconEvent
```

[tauri::tray::TrayIconEvent](https://docs.rs/tauri/latest/tauri/tray/enum.TrayIconEvent.html)

### Click <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayiconevent-click}

```python
class Click
```

[tauri::tray::TrayIconEvent::Click](https://docs.rs/tauri/latest/tauri/tray/enum.TrayIconEvent.html#variant.Click)

#### id <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-click-id}

```python
id: TrayIconId
```

#### position <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-click-position}

```python
position: _PhysicalPositionF64
```

#### rect <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-click-rect}

```python
rect: Rect
```

#### button <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-click-button}

```python
button: MouseButton
```

#### button_state <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-click-button_state}

```python
button_state: MouseButtonState
```

### DoubleClick <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayiconevent-doubleclick}

```python
class DoubleClick
```

[tauri::tray::TrayIconEvent::DoubleClick](https://docs.rs/tauri/latest/tauri/tray/enum.TrayIconEvent.html#variant.DoubleClick)

#### id <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-doubleclick-id}

```python
id: TrayIconId
```

#### position <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-doubleclick-position}

```python
position: _PhysicalPositionF64
```

#### rect <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-doubleclick-rect}

```python
rect: Rect
```

#### button <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-doubleclick-button}

```python
button: MouseButton
```

### Enter <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayiconevent-enter}

```python
class Enter
```

[tauri::tray::TrayIconEvent::Enter](https://docs.rs/tauri/latest/tauri/tray/enum.TrayIconEvent.html#variant.Enter)

#### id <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-enter-id}

```python
id: TrayIconId
```

#### position <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-enter-position}

```python
position: _PhysicalPositionF64
```

#### rect <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-enter-rect}

```python
rect: Rect
```

### Move <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayiconevent-move}

```python
class Move
```

[tauri::tray::TrayIconEvent::Move](https://docs.rs/tauri/latest/tauri/tray/enum.TrayIconEvent.html#variant.Move)

#### id <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-move-id}

```python
id: TrayIconId
```

#### position <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-move-position}

```python
position: _PhysicalPositionF64
```

#### rect <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-move-rect}

```python
rect: Rect
```

### Leave <Badge type="info" text="class" /> {#pytauri-ffi-tray-trayiconevent-leave}

```python
class Leave
```

[tauri::tray::TrayIconEvent::Leave](https://docs.rs/tauri/latest/tauri/tray/enum.TrayIconEvent.html#variant.Leave)

#### id <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-leave-id}

```python
id: TrayIconId
```

#### position <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-leave-position}

```python
position: _PhysicalPositionF64
```

#### rect <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-tray-trayiconevent-leave-rect}

```python
rect: Rect
```

## TrayIconEventType <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-trayiconeventtype}

```python
TrayIconEventType
```

See [TrayIconEvent](/reference/python/pytauri.ffi.tray#pytauri-ffi-tray-trayiconevent) for details.

## TrayIconId <Badge type="info" text="attribute" /> {#pytauri-ffi-tray-trayiconid}

```python
TrayIconId = TypeAliasType('TrayIconId', str)
```

[tauri::tray::TrayIconId](https://docs.rs/tauri/latest/tauri/tray/struct.TrayIconId.html)
