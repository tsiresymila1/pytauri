---
outline: [2, 3]
---

# pytauri.ffi.menu

[tauri::menu](https://docs.rs/tauri/latest/tauri/menu/index.html)

## HELP_SUBMENU_ID <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-help_submenu_id}

```python
HELP_SUBMENU_ID: LiteralString
```

[tauri::menu::HELP_SUBMENU_ID](https://docs.rs/tauri/latest/tauri/menu/constant.HELP_SUBMENU_ID.html)

## WINDOW_SUBMENU_ID <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-window_submenu_id}

```python
WINDOW_SUBMENU_ID: LiteralString
```

[tauri::menu::WINDOW_SUBMENU_ID](https://docs.rs/tauri/latest/tauri/menu/constant.WINDOW_SUBMENU_ID.html)

## AboutMetadata <Badge type="info" text="class" /> {#pytauri-ffi-menu-aboutmetadata}

```python
class AboutMetadata
```

[tauri::menu::AboutMetadata](https://docs.rs/tauri/latest/tauri/menu/struct.AboutMetadata.html)

## CheckMenuItem <Badge type="info" text="class" /> {#pytauri-ffi-menu-checkmenuitem}

```python
class CheckMenuItem
```

[tauri::menu::CheckMenuItem](https://docs.rs/tauri/latest/tauri/menu/struct.CheckMenuItem.html)

### with_id <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-checkmenuitem-with_id}

```python
def with_id(
    manager: ImplManager,
    id: MenuID,
    text: str,
    enabled: bool,
    checked: bool,
    accelerator: Optional[str] = None,
    /,
) -> CheckMenuItem
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-app_handle}

```python
def app_handle() -> AppHandle
```

### id <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-id}

```python
def id() -> MenuID
```

### text <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-text}

```python
def text() -> str
```

### set_text <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-set_text}

```python
def set_text(text: str, /) -> None
```

### is_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-is_enabled}

```python
def is_enabled() -> bool
```

### set_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-set_enabled}

```python
def set_enabled(enabled: bool, /) -> None
```

### set_accelerator <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-set_accelerator}

```python
def set_accelerator(accelerator: Optional[str], /) -> None
```

### is_checked <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-is_checked}

```python
def is_checked() -> bool
```

### set_checked <Badge type="info" text="method" /> {#pytauri-ffi-menu-checkmenuitem-set_checked}

```python
def set_checked(checked: bool, /) -> None
```

## ContextMenu <Badge type="info" text="class" /> {#pytauri-ffi-menu-contextmenu}

```python
class ContextMenu
```

[tauri::menu::ContextMenu](https://docs.rs/tauri/latest/tauri/menu/trait.ContextMenu.html)

### popup <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-contextmenu-popup}

```python
def popup(slf: ImplContextMenu, window: Window, /) -> None
```

### popup_at <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-contextmenu-popup_at}

```python
def popup_at(slf: ImplContextMenu, window: Window, position: PositionType, /) -> None
```

## IconMenuItem <Badge type="info" text="class" /> {#pytauri-ffi-menu-iconmenuitem}

```python
class IconMenuItem
```

[tauri::menu::IconMenuItem](https://docs.rs/tauri/latest/tauri/menu/struct.IconMenuItem.html)

### with_id <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-iconmenuitem-with_id}

```python
def with_id(
    manager: ImplManager,
    id: MenuID,
    text: str,
    enabled: bool,
    icon: Optional[Image] = None,
    accelerator: Optional[str] = None,
    /,
) -> IconMenuItem
```

### with_native_icon <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-iconmenuitem-with_native_icon}

```python
def with_native_icon(
    manager: ImplManager,
    text: str,
    enabled: bool,
    native_icon: Optional[NativeIcon] = None,
    accelerator: Optional[str] = None,
    /,
) -> IconMenuItem
```

### with_id_and_native_icon <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-iconmenuitem-with_id_and_native_icon}

```python
def with_id_and_native_icon(
    manager: ImplManager,
    id: MenuID,
    text: str,
    enabled: bool,
    native_icon: Optional[NativeIcon] = None,
    accelerator: Optional[str] = None,
    /,
) -> IconMenuItem
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-app_handle}

```python
def app_handle() -> AppHandle
```

### id <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-id}

```python
def id() -> MenuID
```

### text <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-text}

```python
def text() -> str
```

### set_text <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-set_text}

```python
def set_text(text: str, /) -> None
```

### is_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-is_enabled}

```python
def is_enabled() -> bool
```

### set_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-set_enabled}

```python
def set_enabled(enabled: bool, /) -> None
```

### set_accelerator <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-set_accelerator}

```python
def set_accelerator(accelerator: Optional[str], /) -> None
```

### set_icon <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-set_icon}

```python
def set_icon(icon: Optional[Image], /) -> None
```

### set_native_icon <Badge type="info" text="method" /> {#pytauri-ffi-menu-iconmenuitem-set_native_icon}

```python
def set_native_icon(native_icon: Optional[NativeIcon], /) -> None
```

## ImplContextMenu <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-implcontextmenu}

```python
ImplContextMenu = TypeAliasType('ImplContextMenu', Union[Menu, Submenu])
```

## Menu <Badge type="info" text="class" /> {#pytauri-ffi-menu-menu}

```python
class Menu
```

[tauri::menu::Menu](https://docs.rs/tauri/latest/tauri/menu/struct.Menu.html)

### with_id <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-menu-with_id}

```python
def with_id(manager: ImplManager, id: MenuID, /) -> Menu
```

### with_items <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-menu-with_items}

```python
def with_items(manager: ImplManager, items: Sequence[MenuItemKind], /) -> Menu
```

### with_id_and_items <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-menu-with_id_and_items}

```python
def with_id_and_items(manager: ImplManager, id: MenuID, items: Sequence[MenuItemKind], /) -> Menu
```

### default <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-menu-default}

```python
def default(app_handle: AppHandle, /) -> Menu
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-app_handle}

```python
def app_handle() -> AppHandle
```

### id <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-id}

```python
def id() -> MenuID
```

### append <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-append}

```python
def append(item: MenuItemKind, /) -> None
```

### append_items <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-append_items}

```python
def append_items(items: Sequence[MenuItemKind], /) -> None
```

### prepend <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-prepend}

```python
def prepend(item: MenuItemKind, /) -> None
```

### prepend_items <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-prepend_items}

```python
def prepend_items(items: Sequence[MenuItemKind], /) -> None
```

### insert <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-insert}

```python
def insert(item: MenuItemKind, position: int, /) -> None
```

### insert_items <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-insert_items}

```python
def insert_items(items: Sequence[MenuItemKind], position: int, /) -> None
```

### remove <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-remove}

```python
def remove(item: MenuItemKind, /) -> None
```

### remove_at <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-remove_at}

```python
def remove_at(position: int, /) -> Optional[MenuItemKind]
```

### get <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-get}

```python
def get(id: MenuID, /) -> Optional[MenuItemKind]
```

### items <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-items}

```python
def items() -> list[MenuItemKind]
```

### set_as_app_menu <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-set_as_app_menu}

```python
def set_as_app_menu() -> None
```

### set_as_window_menu <Badge type="info" text="method" /> {#pytauri-ffi-menu-menu-set_as_window_menu}

```python
def set_as_window_menu(window: Window, /) -> None
```

## MenuEvent <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-menuevent}

```python
MenuEvent = TypeAliasType('MenuEvent', MenuID)
```

[tauri::menu::MenuEvent](https://docs.rs/tauri/latest/tauri/menu/struct.MenuEvent.html)

## MenuID <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-menuid}

```python
MenuID = TypeAliasType('MenuID', str)
```

[tauri::menu::MenuID](https://docs.rs/tauri/latest/tauri/menu/struct.MenuId.html)

## MenuItem <Badge type="info" text="class" /> {#pytauri-ffi-menu-menuitem}

```python
class MenuItem
```

[tauri::menu::MenuItem](https://docs.rs/tauri/latest/tauri/menu/struct.MenuItem.html)

### with_id <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-menuitem-with_id}

```python
def with_id(
    manager: ImplManager,
    id: MenuID,
    text: str,
    enabled: bool,
    accelerator: Optional[str] = None,
    /,
) -> MenuItem
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-app_handle}

```python
def app_handle() -> AppHandle
```

### id <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-id}

```python
def id() -> MenuID
```

### text <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-text}

```python
def text() -> str
```

### set_text <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-set_text}

```python
def set_text(text: str, /) -> None
```

### is_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-is_enabled}

```python
def is_enabled() -> bool
```

### set_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-set_enabled}

```python
def set_enabled(enabled: bool, /) -> None
```

### set_accelerator <Badge type="info" text="method" /> {#pytauri-ffi-menu-menuitem-set_accelerator}

```python
def set_accelerator(accelerator: Optional[str], /) -> None
```

## MenuItemKind <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-menuitemkind}

```python
MenuItemKind
```

[tauri::menu::MenuItemKind](https://docs.rs/tauri/latest/tauri/menu/enum.MenuItemKind.html)

## NativeIcon <Badge type="info" text="class" /> {#pytauri-ffi-menu-nativeicon}

```python
class NativeIcon
```

**Bases:** `Enum`

[tauri::menu::NativeIcon](https://docs.rs/tauri/latest/tauri/menu/enum.NativeIcon.html)

::: warning
This is actually a `Class` disguised as an `Enum`. The order of fields is not guaranteed.
See also: <https://pyo3.rs/v0.23.4/class.html#pyclass-enums>.
:::


### Add <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-add}

```python
Add = auto()
```

### Advanced <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-advanced}

```python
Advanced = auto()
```

### Bluetooth <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-bluetooth}

```python
Bluetooth = auto()
```

### Bookmarks <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-bookmarks}

```python
Bookmarks = auto()
```

### Caution <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-caution}

```python
Caution = auto()
```

### ColorPanel <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-colorpanel}

```python
ColorPanel = auto()
```

### ColumnView <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-columnview}

```python
ColumnView = auto()
```

### Computer <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-computer}

```python
Computer = auto()
```

### EnterFullScreen <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-enterfullscreen}

```python
EnterFullScreen = auto()
```

### Everyone <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-everyone}

```python
Everyone = auto()
```

### ExitFullScreen <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-exitfullscreen}

```python
ExitFullScreen = auto()
```

### FlowView <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-flowview}

```python
FlowView = auto()
```

### Folder <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-folder}

```python
Folder = auto()
```

### FolderBurnable <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-folderburnable}

```python
FolderBurnable = auto()
```

### FolderSmart <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-foldersmart}

```python
FolderSmart = auto()
```

### FollowLinkFreestanding <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-followlinkfreestanding}

```python
FollowLinkFreestanding = auto()
```

### FontPanel <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-fontpanel}

```python
FontPanel = auto()
```

### GoLeft <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-goleft}

```python
GoLeft = auto()
```

### GoRight <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-goright}

```python
GoRight = auto()
```

### Home <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-home}

```python
Home = auto()
```

### IChatTheater <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-ichattheater}

```python
IChatTheater = auto()
```

### IconView <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-iconview}

```python
IconView = auto()
```

### Info <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-info}

```python
Info = auto()
```

### InvalidDataFreestanding <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-invaliddatafreestanding}

```python
InvalidDataFreestanding = auto()
```

### LeftFacingTriangle <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-leftfacingtriangle}

```python
LeftFacingTriangle = auto()
```

### ListView <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-listview}

```python
ListView = auto()
```

### LockLocked <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-locklocked}

```python
LockLocked = auto()
```

### LockUnlocked <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-lockunlocked}

```python
LockUnlocked = auto()
```

### MenuMixedState <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-menumixedstate}

```python
MenuMixedState = auto()
```

### MenuOnState <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-menuonstate}

```python
MenuOnState = auto()
```

### MobileMe <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-mobileme}

```python
MobileMe = auto()
```

### MultipleDocuments <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-multipledocuments}

```python
MultipleDocuments = auto()
```

### Network <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-network}

```python
Network = auto()
```

### Path <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-path}

```python
Path = auto()
```

### PreferencesGeneral <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-preferencesgeneral}

```python
PreferencesGeneral = auto()
```

### QuickLook <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-quicklook}

```python
QuickLook = auto()
```

### RefreshFreestanding <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-refreshfreestanding}

```python
RefreshFreestanding = auto()
```

### Refresh <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-refresh}

```python
Refresh = auto()
```

### Remove <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-remove}

```python
Remove = auto()
```

### RevealFreestanding <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-revealfreestanding}

```python
RevealFreestanding = auto()
```

### RightFacingTriangle <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-rightfacingtriangle}

```python
RightFacingTriangle = auto()
```

### Share <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-share}

```python
Share = auto()
```

### Slideshow <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-slideshow}

```python
Slideshow = auto()
```

### SmartBadge <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-smartbadge}

```python
SmartBadge = auto()
```

### StatusAvailable <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-statusavailable}

```python
StatusAvailable = auto()
```

### StatusNone <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-statusnone}

```python
StatusNone = auto()
```

### StatusPartiallyAvailable <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-statuspartiallyavailable}

```python
StatusPartiallyAvailable = auto()
```

### StatusUnavailable <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-statusunavailable}

```python
StatusUnavailable = auto()
```

### StopProgressFreestanding <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-stopprogressfreestanding}

```python
StopProgressFreestanding = auto()
```

### StopProgress <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-stopprogress}

```python
StopProgress = auto()
```

### TrashEmpty <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-trashempty}

```python
TrashEmpty = auto()
```

### TrashFull <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-trashfull}

```python
TrashFull = auto()
```

### User <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-user}

```python
User = auto()
```

### UserAccounts <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-useraccounts}

```python
UserAccounts = auto()
```

### UserGroup <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-usergroup}

```python
UserGroup = auto()
```

### UserGuest <Badge type="info" text="attribute" /> {#pytauri-ffi-menu-nativeicon-userguest}

```python
UserGuest = auto()
```

## PredefinedMenuItem <Badge type="info" text="class" /> {#pytauri-ffi-menu-predefinedmenuitem}

```python
class PredefinedMenuItem
```

[tauri::menu::PredefinedMenuItem](https://docs.rs/tauri/latest/tauri/menu/struct.PredefinedMenuItem.html)

### separator <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-separator}

```python
def separator(manager: ImplManager, /) -> PredefinedMenuItem
```

### copy <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-copy}

```python
def copy(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### cut <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-cut}

```python
def cut(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### paste <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-paste}

```python
def paste(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### select_all <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-select_all}

```python
def select_all(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### undo <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-undo}

```python
def undo(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### redo <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-redo}

```python
def redo(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### minimize <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-minimize}

```python
def minimize(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### maximize <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-maximize}

```python
def maximize(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### fullscreen <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-fullscreen}

```python
def fullscreen(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### hide <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-hide}

```python
def hide(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### hide_others <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-hide_others}

```python
def hide_others(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### show_all <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-show_all}

```python
def show_all(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### close_window <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-close_window}

```python
def close_window(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### quit <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-quit}

```python
def quit(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### about <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-about}

```python
def about(
    manager: ImplManager,
    text: Optional[str] = None,
    metadata: Optional[AboutMetadata] = None,
    /,
) -> PredefinedMenuItem
```

### services <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-predefinedmenuitem-services}

```python
def services(manager: ImplManager, text: Optional[str] = None, /) -> PredefinedMenuItem
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-menu-predefinedmenuitem-app_handle}

```python
def app_handle() -> AppHandle
```

### id <Badge type="info" text="method" /> {#pytauri-ffi-menu-predefinedmenuitem-id}

```python
def id() -> MenuID
```

### text <Badge type="info" text="method" /> {#pytauri-ffi-menu-predefinedmenuitem-text}

```python
def text() -> str
```

### set_text <Badge type="info" text="method" /> {#pytauri-ffi-menu-predefinedmenuitem-set_text}

```python
def set_text(text: str, /) -> None
```

## Submenu <Badge type="info" text="class" /> {#pytauri-ffi-menu-submenu}

```python
class Submenu
```

[tauri::menu::Submenu](https://docs.rs/tauri/latest/tauri/menu/struct.Submenu.html)

### with_id <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-submenu-with_id}

```python
def with_id(manager: ImplManager, id: MenuID, text: str, enabled: bool, /) -> Submenu
```

### with_items <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-submenu-with_items}

```python
def with_items(
    manager: ImplManager,
    text: str,
    enabled: bool,
    items: Sequence[MenuItemKind],
    /,
) -> Submenu
```

### with_id_and_items <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-menu-submenu-with_id_and_items}

```python
def with_id_and_items(
    manager: ImplManager,
    id: MenuID,
    text: str,
    enabled: bool,
    items: Sequence[MenuItemKind],
    /,
) -> Submenu
```

### app_handle <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-app_handle}

```python
def app_handle() -> AppHandle
```

### id <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-id}

```python
def id() -> MenuID
```

### append <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-append}

```python
def append(item: MenuItemKind, /) -> None
```

### append_items <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-append_items}

```python
def append_items(items: Sequence[MenuItemKind], /) -> None
```

### prepend <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-prepend}

```python
def prepend(item: MenuItemKind, /) -> None
```

### prepend_items <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-prepend_items}

```python
def prepend_items(items: Sequence[MenuItemKind], /) -> None
```

### insert <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-insert}

```python
def insert(item: MenuItemKind, position: int, /) -> None
```

### insert_items <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-insert_items}

```python
def insert_items(items: Sequence[MenuItemKind], position: int, /) -> None
```

### remove <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-remove}

```python
def remove(item: MenuItemKind, /) -> None
```

### remove_at <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-remove_at}

```python
def remove_at(position: int, /) -> Optional[MenuItemKind]
```

### get <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-get}

```python
def get(id: MenuID, /) -> Optional[MenuItemKind]
```

### items <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-items}

```python
def items() -> list[MenuItemKind]
```

### text <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-text}

```python
def text() -> str
```

### set_text <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-set_text}

```python
def set_text(text: str, /) -> None
```

### is_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-is_enabled}

```python
def is_enabled() -> bool
```

### set_enabled <Badge type="info" text="method" /> {#pytauri-ffi-menu-submenu-set_enabled}

```python
def set_enabled(enabled: bool, /) -> None
```
