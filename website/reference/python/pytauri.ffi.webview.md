---
outline: [2, 3]
---

# pytauri.ffi.webview

[tauri::webview](https://docs.rs/tauri/latest/tauri/webview/index.html)

## Color <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-color}

```python
Color = TypeAliasType('Color', tuple[int, int, int, int])
```

[tauri::webview::Color](https://docs.rs/tauri/latest/tauri/webview/struct.Color.html)

`(r, g, b, a): u8`

## Cookie <Badge type="info" text="class" /> {#pytauri-ffi-webview-cookie}

```python
class Cookie
```

**Bases:** `TypedDict`

[cookie::Cookie](https://docs.rs/cookie/latest/cookie/struct.Cookie.html)

### key <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-key}

```python
key: str
```

### value <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-value}

```python
value: str
```

### max_age <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-max_age}

```python
max_age: NotRequired[Optional[int]]
```

### expires <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-expires}

```python
expires: NotRequired[Optional[datetime.datetime]]
```

### path <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-path}

```python
path: NotRequired[Optional[str]]
```

### domain <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-domain}

```python
domain: NotRequired[Optional[str]]
```

### secure <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-secure}

```python
secure: NotRequired[Optional[bool]]
```

### httponly <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-httponly}

```python
httponly: NotRequired[Optional[bool]]
```

### samesite <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-samesite}

```python
samesite: NotRequired[Optional[SameSite]]
```

### partitioned <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-cookie-partitioned}

```python
partitioned: NotRequired[Optional[bool]]
```

## SameSite <Badge type="info" text="class" /> {#pytauri-ffi-webview-samesite}

```python
class SameSite
```

**Bases:** `Enum`

[cookie::SameSite](https://docs.rs/cookie/latest/cookie/enum.SameSite.html)

### Strict <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-samesite-strict}

```python
Strict = auto()
```

### Lax <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-samesite-lax}

```python
Lax = auto()
```

### None_ <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-samesite-none_}

```python
None_ = auto()
```

## Webview <Badge type="info" text="class" /> {#pytauri-ffi-webview-webview}

```python
class Webview
```

[tauri::webview::Webview](https://docs.rs/tauri/latest/tauri/webview/struct.Webview.html)

### window <Badge type="info" text="method" /> {#pytauri-ffi-webview-webview-window}

```python
def window() -> Window
```

## WebviewWindow <Badge type="info" text="class" /> {#pytauri-ffi-webview-webviewwindow}

```python
class WebviewWindow
```

[tauri::webview::WebviewWindow](https://docs.rs/tauri/latest/tauri/webview/struct.WebviewWindow.html)

### run_on_main_thread <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-run_on_main_thread}

```python
def run_on_main_thread(handler: Callable[[], object], /) -> None
```

Runs the given closure on the main thread.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### label <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-label}

```python
def label() -> str
```

### on_window_event <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-on_window_event}

```python
def on_window_event(handler: Callable[[WindowEventType], None], /) -> None
```

Registers a window event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### on_webview_event <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-on_webview_event}

```python
def on_webview_event(handler: Callable[[WebviewEventType], None], /) -> None
```

Registers a window event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### on_menu_event <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-on_menu_event}

```python
def on_menu_event(handler: Callable[[Self, MenuEvent], None], /) -> None
```

Registers a global menu event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### menu <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-menu}

```python
def menu() -> Optional[Menu]
```

### set_menu <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_menu}

```python
def set_menu(menu: Menu, /) -> Optional[Menu]
```

### remove_menu <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-remove_menu}

```python
def remove_menu() -> Optional[Menu]
```

### hide_menu <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-hide_menu}

```python
def hide_menu() -> None
```

### show_menu <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-show_menu}

```python
def show_menu() -> None
```

### is_menu_visible <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_menu_visible}

```python
def is_menu_visible() -> bool
```

### popup_menu <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-popup_menu}

```python
def popup_menu(menu: ImplContextMenu, /) -> None
```

### popup_menu_at <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-popup_menu_at}

```python
def popup_menu_at(menu: ImplContextMenu, position: PositionType, /) -> None
```

### scale_factor <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-scale_factor}

```python
def scale_factor() -> float
```

### inner_position <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-inner_position}

```python
def inner_position() -> _PhysicalPositionI32
```

### outer_position <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-outer_position}

```python
def outer_position() -> _PhysicalPositionI32
```

### inner_size <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-inner_size}

```python
def inner_size() -> _PhysicalSizeU32
```

### outer_size <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-outer_size}

```python
def outer_size() -> _PhysicalSizeU32
```

### is_fullscreen <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_fullscreen}

```python
def is_fullscreen() -> bool
```

### is_minimized <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_minimized}

```python
def is_minimized() -> bool
```

### is_maximized <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_maximized}

```python
def is_maximized() -> bool
```

### is_focused <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_focused}

```python
def is_focused() -> bool
```

### is_decorated <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_decorated}

```python
def is_decorated() -> bool
```

### is_resizable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_resizable}

```python
def is_resizable() -> bool
```

### is_enabled <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_enabled}

```python
def is_enabled() -> bool
```

### is_always_on_top <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_always_on_top}

```python
def is_always_on_top() -> bool
```

### is_maximizable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_maximizable}

```python
def is_maximizable() -> bool
```

### is_minimizable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_minimizable}

```python
def is_minimizable() -> bool
```

### is_closable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_closable}

```python
def is_closable() -> bool
```

### is_visible <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_visible}

```python
def is_visible() -> bool
```

### title <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-title}

```python
def title() -> str
```

### current_monitor <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-current_monitor}

```python
def current_monitor() -> Optional[Monitor]
```

### primary_monitor <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-primary_monitor}

```python
def primary_monitor() -> Optional[Monitor]
```

### monitor_from_point <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-monitor_from_point}

```python
def monitor_from_point(x: float, y: float, /) -> Optional[Monitor]
```

### available_monitors <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-available_monitors}

```python
def available_monitors() -> list[Monitor]
```

### theme <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-theme}

```python
def theme() -> Theme
```

### cursor_position <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-cursor_position}

```python
def cursor_position() -> _PhysicalPositionF64
```

### center <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-center}

```python
def center() -> None
```

### request_user_attention <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-request_user_attention}

```python
def request_user_attention(attention_type: Optional[UserAttentionType], /) -> None
```

### set_resizable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_resizable}

```python
def set_resizable(resizable: bool, /) -> None
```

### set_enabled <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_enabled}

```python
def set_enabled(enabled: bool, /) -> None
```

### set_maximizable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_maximizable}

```python
def set_maximizable(maximizable: bool, /) -> None
```

### set_minimizable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_minimizable}

```python
def set_minimizable(minimizable: bool, /) -> None
```

### set_closable <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_closable}

```python
def set_closable(closable: bool, /) -> None
```

### set_title <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_title}

```python
def set_title(title: str, /) -> None
```

### maximize <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-maximize}

```python
def maximize() -> None
```

### unmaximize <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-unmaximize}

```python
def unmaximize() -> None
```

### minimize <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-minimize}

```python
def minimize() -> None
```

### unminimize <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-unminimize}

```python
def unminimize() -> None
```

### show <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-show}

```python
def show() -> None
```

### hide <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-hide}

```python
def hide() -> None
```

### close <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-close}

```python
def close() -> None
```

### destroy <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-destroy}

```python
def destroy() -> None
```

### set_decorations <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_decorations}

```python
def set_decorations(decorations: bool, /) -> None
```

### set_shadow <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_shadow}

```python
def set_shadow(shadow: bool, /) -> None
```

### set_effects <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_effects}

```python
def set_effects(effects: Optional[Effects], /) -> None
```

### set_always_on_bottom <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_always_on_bottom}

```python
def set_always_on_bottom(always_on_bottom: bool, /) -> None
```

### set_always_on_top <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_always_on_top}

```python
def set_always_on_top(always_on_top: bool, /) -> None
```

### set_visible_on_all_workspaces <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_visible_on_all_workspaces}

```python
def set_visible_on_all_workspaces(visible_on_all_workspaces: bool, /) -> None
```

### set_content_protected <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_content_protected}

```python
def set_content_protected(protected: bool, /) -> None
```

### set_size <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_size}

```python
def set_size(size: SizeType, /) -> None
```

### set_min_size <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_min_size}

```python
def set_min_size(size: Optional[SizeType], /) -> None
```

### set_max_size <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_max_size}

```python
def set_max_size(size: Optional[SizeType], /) -> None
```

### set_position <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_position}

```python
def set_position(position: PositionType, /) -> None
```

### set_fullscreen <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_fullscreen}

```python
def set_fullscreen(fullscreen: bool, /) -> None
```

### set_focus <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_focus}

```python
def set_focus() -> None
```

### set_icon <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_icon}

```python
def set_icon(icon: Image, /) -> None
```

### set_background_color <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_background_color}

```python
def set_background_color(color: Optional[Color], /) -> None
```

### set_skip_taskbar <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_skip_taskbar}

```python
def set_skip_taskbar(skip: bool, /) -> None
```

### set_cursor_grab <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_cursor_grab}

```python
def set_cursor_grab(grab: bool, /) -> None
```

### set_cursor_visible <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_cursor_visible}

```python
def set_cursor_visible(visible: bool, /) -> None
```

### set_cursor_icon <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_cursor_icon}

```python
def set_cursor_icon(icon: CursorIcon, /) -> None
```

### set_cursor_position <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_cursor_position}

```python
def set_cursor_position(position: PositionType, /) -> None
```

### set_ignore_cursor_events <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_ignore_cursor_events}

```python
def set_ignore_cursor_events(ignore: bool, /) -> None
```

### start_dragging <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-start_dragging}

```python
def start_dragging() -> None
```

### set_overlay_icon <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_overlay_icon}

```python
def set_overlay_icon(icon: Optional[Image], /) -> None
```

### set_badge_count <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_badge_count}

```python
def set_badge_count(count: Optional[int], /) -> None
```

### set_badge_label <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_badge_label}

```python
def set_badge_label(label: Optional[str], /) -> None
```

### set_progress_bar <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_progress_bar}

```python
def set_progress_bar(progress_state: ProgressBarState, /) -> None
```

### set_title_bar_style <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_title_bar_style}

```python
def set_title_bar_style(style: TitleBarStyle, /) -> None
```

### set_theme <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_theme}

```python
def set_theme(theme: Optional[Theme], /) -> None
```

### print <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-print}

```python
def print() -> None
```

### url <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-url}

```python
def url() -> Url
```

### navigate <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-navigate}

```python
def navigate(url: Url, /) -> None
```

### reload <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-reload}

```python
def reload() -> None
```

### eval <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-eval}

```python
def eval(js: str, /) -> None
```

### open_devtools <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-open_devtools}

```python
def open_devtools() -> None
```

### close_devtools <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-close_devtools}

```python
def close_devtools() -> None
```

### is_devtools_open <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-is_devtools_open}

```python
def is_devtools_open() -> bool
```

### set_zoom <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_zoom}

```python
def set_zoom(scale_factor: float, /) -> None
```

### clear_all_browsing_data <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-clear_all_browsing_data}

```python
def clear_all_browsing_data() -> None
```

### cookies_for_url <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-cookies_for_url}

```python
def cookies_for_url(url: Url, /) -> list[Cookie]
```

### cookies <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-cookies}

```python
def cookies() -> list[Cookie]
```

### set_cookie <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-set_cookie}

```python
def set_cookie(cookie: Cookie, /) -> None
```

### delete_cookie <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-delete_cookie}

```python
def delete_cookie(cookie: Cookie, /) -> None
```

### as_ref_webview <Badge type="info" text="method" /> {#pytauri-ffi-webview-webviewwindow-as_ref_webview}

```python
def as_ref_webview() -> Webview
```

## WebviewWindowBuilder <Badge type="info" text="class" /> {#pytauri-ffi-webview-webviewwindowbuilder}

```python
class WebviewWindowBuilder
```

[tauri::webview::WebviewWindowBuilder](https://docs.rs/tauri/latest/tauri/webview/struct.WebviewWindowBuilder.html)

### build <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-webview-webviewwindowbuilder-build}

```python
def build(
    manager: ImplManager,
    label: str,
    url: WebviewUrlType,
    /,
    **kwargs: Unpack[WebviewWindowBuilderArgs] = {},
) -> WebviewWindow
```

### from_config <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-webview-webviewwindowbuilder-from_config}

```python
def from_config(
    manager: ImplManager,
    config: PySerdeFrom[_WindowConfigFrom],
    /,
    **kwargs: Unpack[WebviewWindowBuilderArgs] = {},
) -> WebviewWindow
```

## WebviewWindowBuilderArgs <Badge type="info" text="class" /> {#pytauri-ffi-webview-webviewwindowbuilderargs}

```python
class WebviewWindowBuilderArgs
```

**Bases:** `_BaseWebviewWindowBuilderArgs`

[tauri::webview::WebviewWindowBuilder](https://docs.rs/tauri/latest/tauri/webview/struct.WebviewWindowBuilder.html)

### on_navigation <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-on_navigation}

```python
on_navigation: NotRequired[Callable[[Url], bool]]
```

### on_document_title_changed <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-on_document_title_changed}

```python
on_document_title_changed: NotRequired[Callable[[WebviewWindow, str], None]]
```

### menu <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-menu}

```python
menu: NotRequired[Menu]
```

### center <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-center}

```python
center: NotRequired[bool]
```

### position <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-position}

```python
position: NotRequired[tuple[float, float]]
```

### inner_size <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-inner_size}

```python
inner_size: NotRequired[tuple[float, float]]
```

### min_inner_size <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-min_inner_size}

```python
min_inner_size: NotRequired[tuple[float, float]]
```

### max_inner_size <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-max_inner_size}

```python
max_inner_size: NotRequired[tuple[float, float]]
```

### prevent_overflow <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-prevent_overflow}

```python
prevent_overflow: NotRequired[bool]
```

### prevent_overflow_with_margin <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-prevent_overflow_with_margin}

```python
prevent_overflow_with_margin: NotRequired[SizeType]
```

### resizable <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-resizable}

```python
resizable: NotRequired[bool]
```

### maximizable <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-maximizable}

```python
maximizable: NotRequired[bool]
```

### minimizable <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-minimizable}

```python
minimizable: NotRequired[bool]
```

### closable <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-closable}

```python
closable: NotRequired[bool]
```

### title <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-title}

```python
title: NotRequired[str]
```

### fullscreen <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-fullscreen}

```python
fullscreen: NotRequired[bool]
```

### focusable <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-focusable}

```python
focusable: NotRequired[bool]
```

### focused <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-focused}

```python
focused: NotRequired[bool]
```

### maximized <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-maximized}

```python
maximized: NotRequired[bool]
```

### visible <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-visible}

```python
visible: NotRequired[bool]
```

### theme <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-theme}

```python
theme: NotRequired[Optional[Theme]]
```

### decorations <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-decorations}

```python
decorations: NotRequired[bool]
```

### always_on_bottom <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-always_on_bottom}

```python
always_on_bottom: NotRequired[bool]
```

### always_on_top <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-always_on_top}

```python
always_on_top: NotRequired[bool]
```

### visible_on_all_workspaces <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-visible_on_all_workspaces}

```python
visible_on_all_workspaces: NotRequired[bool]
```

### content_protected <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-content_protected}

```python
content_protected: NotRequired[bool]
```

### icon <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-icon}

```python
icon: NotRequired[Image]
```

### skip_taskbar <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-skip_taskbar}

```python
skip_taskbar: NotRequired[bool]
```

### window_classname <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-window_classname}

```python
window_classname: NotRequired[str]
```

### shadow <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-shadow}

```python
shadow: NotRequired[bool]
```

### parent <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-parent}

```python
parent: NotRequired[WebviewWindow]
```

### effects <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-effects}

```python
effects: NotRequired[Effects]
```

### accept_first_mouse <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-accept_first_mouse}

```python
accept_first_mouse: NotRequired[bool]
```

### initialization_script <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-initialization_script}

```python
initialization_script: NotRequired[str]
```

### initialization_script_for_all_frames <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-initialization_script_for_all_frames}

```python
initialization_script_for_all_frames: NotRequired[str]
```

### user_agent <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-user_agent}

```python
user_agent: NotRequired[str]
```

### additional_browser_args <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-additional_browser_args}

```python
additional_browser_args: NotRequired[str]
```

### data_directory <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-data_directory}

```python
data_directory: NotRequired[Pyo3PathInto]
```

### disable_drag_drop_handler <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-disable_drag_drop_handler}

```python
disable_drag_drop_handler: NotRequired[bool]
```

### enable_clipboard_access <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-enable_clipboard_access}

```python
enable_clipboard_access: NotRequired[bool]
```

### incognito <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-incognito}

```python
incognito: NotRequired[bool]
```

### auto_resize <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-auto_resize}

```python
auto_resize: NotRequired[bool]
```

### proxy_url <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-proxy_url}

```python
proxy_url: NotRequired[Url]
```

### transparent <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-transparent}

```python
transparent: NotRequired[bool]
```

### zoom_hotkeys_enabled <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-zoom_hotkeys_enabled}

```python
zoom_hotkeys_enabled: NotRequired[bool]
```

### browser_extensions_enabled <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-browser_extensions_enabled}

```python
browser_extensions_enabled: NotRequired[bool]
```

### extensions_path <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-extensions_path}

```python
extensions_path: NotRequired[Pyo3PathInto]
```

### use_https_scheme <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-use_https_scheme}

```python
use_https_scheme: NotRequired[bool]
```

### devtools <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-devtools}

```python
devtools: NotRequired[bool]
```

### background_color <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-background_color}

```python
background_color: NotRequired[Color]
```

### disable_javascript <Badge type="info" text="attribute" /> {#pytauri-ffi-webview-webviewwindowbuilderargs-disable_javascript}

```python
disable_javascript: NotRequired[bool]
```
