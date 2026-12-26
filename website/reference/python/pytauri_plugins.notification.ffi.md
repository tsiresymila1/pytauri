---
outline: [2, 3]
---

# pytauri_plugins.notification.ffi

Original FFI interface module.

::: warning
All APIs under this module should not be considered stable.
You should use the re-exported APIs under the top-level module.
:::


## ImplNotificationExt <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-implnotificationext}

```python
ImplNotificationExt: TypeAlias = ImplManager
```

The implementers of `NotificationExt`.

## NotificationBuilder <Badge type="info" text="class" /> {#pytauri_plugins-notification-ffi-notificationbuilder}

```python
class NotificationBuilder
```

[tauri_plugin_notification::NotificationBuilder](https://docs.rs/tauri-plugin-notification/latest/tauri_plugin_notification/struct.NotificationBuilder.html)

### show <Badge type="info" text="method" /> {#pytauri_plugins-notification-ffi-notificationbuilder-show}

```python
def show(**kwargs: Unpack[NotificationBuilderArgs] = {}) -> None
```

Consume this builder and show the notification.

**FIXME, XXX, TODO:**

See: <https://github.com/tauri-apps/tauri/issues/3700>

On windows, you must install the package via the `.msi` or `nsis`, or `tauri-plugin-notification` will not work.

Tracker issue: <https://github.com/tauri-apps/plugins-workspace/issues/2156>

## NotificationBuilderArgs <Badge type="info" text="class" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs}

```python
class NotificationBuilderArgs
```

**Bases:** `TypedDict`

[tauri_plugin_notification::NotificationBuilder](https://docs.rs/tauri-plugin-notification/latest/tauri_plugin_notification/struct.NotificationBuilder.html)

### id <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-id}

```python
id: int
```

### channel_id <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-channel_id}

```python
channel_id: str
```

### title <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-title}

```python
title: str
```

### body <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-body}

```python
body: str
```

### large_body <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-large_body}

```python
large_body: str
```

### summary <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-summary}

```python
summary: str
```

### action_type_id <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-action_type_id}

```python
action_type_id: str
```

### group <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-group}

```python
group: str
```

### group_summary <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-group_summary}

```python
group_summary: bool
```

### sound <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-sound}

```python
sound: str
```

### inbox_line <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-inbox_line}

```python
inbox_line: str
```

### icon <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-icon}

```python
icon: str
```

### large_icon <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-large_icon}

```python
large_icon: str
```

### icon_color <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-icon_color}

```python
icon_color: str
```

### ongoing <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-ongoing}

```python
ongoing: bool
```

### auto_cancel <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-auto_cancel}

```python
auto_cancel: bool
```

### silent <Badge type="info" text="attribute" /> {#pytauri_plugins-notification-ffi-notificationbuilderargs-silent}

```python
silent: bool
```

## NotificationExt <Badge type="info" text="class" /> {#pytauri_plugins-notification-ffi-notificationext}

```python
class NotificationExt
```

[tauri_plugin_notification::NotificationExt](https://docs.rs/tauri-plugin-notification/latest/tauri_plugin_notification/trait.NotificationExt.html)

### builder <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_plugins-notification-ffi-notificationext-builder}

```python
def builder(slf: ImplNotificationExt, /) -> NotificationBuilder
```

Create a new notification builder.

## init <Badge type="info" text="function" /> {#pytauri_plugins-notification-ffi-init}

```python
def init() -> Plugin
```

[tauri_plugin_notification::init](https://docs.rs/tauri-plugin-notification/latest/tauri_plugin_notification/fn.init.html)
