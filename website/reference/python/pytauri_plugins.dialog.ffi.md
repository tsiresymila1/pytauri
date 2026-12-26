---
outline: [2, 3]
---

# pytauri_plugins.dialog.ffi

Original FFI interface module.

::: warning
All APIs under this module should not be considered stable.
You should use the re-exported APIs under the top-level module.
:::


## DialogExt <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-dialogext}

```python
class DialogExt
```

[tauri_plugin_dialog::DialogExt](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/trait.DialogExt.html)

### message <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_plugins-dialog-ffi-dialogext-message}

```python
def message(slf: ImplDialogExt, message: str, /) -> MessageDialogBuilder
```

### file <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_plugins-dialog-ffi-dialogext-file}

```python
def file(slf: ImplDialogExt, /) -> FileDialogBuilder
```

## FileDialogBuilder <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder}

```python
class FileDialogBuilder
```

[tauri_plugin_dialog::FileDialogBuilder](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/struct.FileDialogBuilder.html)

### pick_file <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-pick_file}

```python
def pick_file(
    handler: Callable[[Optional[FilePath]], object],
    /,
    **kwargs: Unpack[FileDialogBuilderArgs] = {},
) -> None
```

### blocking_pick_file <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-blocking_pick_file}

```python
def blocking_pick_file(**kwargs: Unpack[FileDialogBuilderArgs] = {}) -> Optional[FilePath]
```

### pick_files <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-pick_files}

```python
def pick_files(
    handler: Callable[[Optional[list[FilePath]]], object],
    /,
    **kwargs: Unpack[FileDialogBuilderArgs] = {},
) -> None
```

### blocking_pick_files <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-blocking_pick_files}

```python
def blocking_pick_files(**kwargs: Unpack[FileDialogBuilderArgs] = {}) -> Optional[list[FilePath]]
```

### pick_folder <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-pick_folder}

```python
def pick_folder(
    handler: Callable[[Optional[FilePath]], object],
    /,
    **kwargs: Unpack[FileDialogBuilderArgs] = {},
) -> None
```

### blocking_pick_folder <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-blocking_pick_folder}

```python
def blocking_pick_folder(**kwargs: Unpack[FileDialogBuilderArgs] = {}) -> Optional[FilePath]
```

### pick_folders <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-pick_folders}

```python
def pick_folders(
    handler: Callable[[Optional[list[FilePath]]], object],
    /,
    **kwargs: Unpack[FileDialogBuilderArgs] = {},
) -> None
```

### blocking_pick_folders <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-blocking_pick_folders}

```python
def blocking_pick_folders(**kwargs: Unpack[FileDialogBuilderArgs] = {}) -> Optional[list[FilePath]]
```

### save_file <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-save_file}

```python
def save_file(
    handler: Callable[[Optional[FilePath]], object],
    /,
    **kwargs: Unpack[FileDialogBuilderArgs] = {},
) -> None
```

### blocking_save_file <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-filedialogbuilder-blocking_save_file}

```python
def blocking_save_file(**kwargs: Unpack[FileDialogBuilderArgs] = {}) -> Optional[FilePath]
```

## FileDialogBuilderArgs <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs}

```python
class FileDialogBuilderArgs
```

**Bases:** `TypedDict`

[tauri_plugin_dialog::FileDialogBuilder](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/struct.FileDialogBuilder.html)

### add_filter <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs-add_filter}

```python
add_filter: tuple[str, Sequence[str]]
```

(name, extensions)

### set_directory <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs-set_directory}

```python
set_directory: Pyo3PathFrom
```

### set_file_name <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs-set_file_name}

```python
set_file_name: str
```

### set_parent <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs-set_parent}

```python
set_parent: _HasWindowHandleAndHasDisplayHandle
```

### set_title <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs-set_title}

```python
set_title: str
```

### set_can_create_directories <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filedialogbuilderargs-set_can_create_directories}

```python
set_can_create_directories: bool
```

## FilePath <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-filepath}

```python
FilePath = TypeAliasType('FilePath', Pyo3PathInto)
```

[tauri_plugin_dialog::FilePath](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/enum.FilePath.html)

## ImplDialogExt <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-impldialogext}

```python
ImplDialogExt: TypeAlias = ImplManager
```

The implementers of `DialogExt`.

## MessageDialogBuilder <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilder}

```python
class MessageDialogBuilder
```

[tauri_plugin_dialog::MessageDialogBuilder](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/struct.MessageDialogBuilder.html)

### blocking_show <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilder-blocking_show}

```python
def blocking_show(**kwargs: Unpack[MessageDialogBuilderArgs] = {}) -> bool
```

### show <Badge type="info" text="method" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilder-show}

```python
def show(
    handler: Callable[[bool], object],
    /,
    **kwargs: Unpack[MessageDialogBuilderArgs] = {},
) -> None
```

## MessageDialogBuilderArgs <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilderargs}

```python
class MessageDialogBuilderArgs
```

**Bases:** `TypedDict`

[tauri_plugin_dialog::MessageDialogBuilder](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/struct.MessageDialogBuilder.html)

### title <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilderargs-title}

```python
title: str
```

### parent <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilderargs-parent}

```python
parent: _HasWindowHandleAndHasDisplayHandle
```

### buttons <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilderargs-buttons}

```python
buttons: MessageDialogButtonsType
```

### kind <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogbuilderargs-kind}

```python
kind: MessageDialogKind
```

## MessageDialogButtons <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttons}

```python
class MessageDialogButtons
```

[tauri_plugin_dialog::MessageDialogButtons](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/enum.MessageDialogButtons.html)

### Ok <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttons-ok}

```python
class Ok
```

### OkCancel <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttons-okcancel}

```python
class OkCancel
```

### YesNo <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttons-yesno}

```python
class YesNo
```

### OkCustom <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttons-okcustom}

```python
class OkCustom
```

**Bases:** `tuple[str]`

### OkCancelCustom <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttons-okcancelcustom}

```python
class OkCancelCustom
```

**Bases:** `tuple[str, str]`

## MessageDialogButtonsType <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogbuttonstype}

```python
MessageDialogButtonsType
```

See [MessageDialogButtons](/reference/python/pytauri_plugins.dialog#pytauri_plugins-dialog-messagedialogbuttons) for details.

## MessageDialogKind <Badge type="info" text="class" /> {#pytauri_plugins-dialog-ffi-messagedialogkind}

```python
class MessageDialogKind
```

**Bases:** `Enum`

[tauri_plugin_dialog::MessageDialogKind](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/enum.MessageDialogKind.html)

### Info <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogkind-info}

```python
Info = auto()
```

### Warning <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogkind-warning}

```python
Warning = auto()
```

### Error <Badge type="info" text="attribute" /> {#pytauri_plugins-dialog-ffi-messagedialogkind-error}

```python
Error = auto()
```

## init <Badge type="info" text="function" /> {#pytauri_plugins-dialog-ffi-init}

```python
def init() -> Plugin
```

[tauri_plugin_dialog::init](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/fn.init.html)
