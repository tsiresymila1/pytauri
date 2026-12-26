---
outline: [2, 3]
---

# pytauri_wheel.android

Android features written in Kotlin, called from Python: see [`pytauri_wheel.mobile`](/reference/python/pytauri_wheel.mobile).

An `AndroidPlugin` is a [MobilePlugin](/reference/python/pytauri_wheel.mobile#pytauri_wheel-mobile-mobileplugin), which also works on
iOS, with the permissions of Android.

## IS_ANDROID <Badge type="info" text="attribute" /> {#pytauri_wheel-android-is_android}

```python
IS_ANDROID = hasattr(sys, 'getandroidapilevel')
```

Whether the app runs on Android.

## AndroidPlugin <Badge type="info" text="class" /> {#pytauri_wheel-android-androidplugin}

```python
class AndroidPlugin
```

**Bases:** `MobilePlugin`

The Kotlin plugin `name`, as declared in its `plugin.toml`.

### request_permission <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-android-androidplugin-request_permission}

```python
async def request_permission(*names: str = ()) -> bool
```

Ask the user for permissions (`android.permission.CAMERA`), if needed.

`plugin.toml` lists them too. Android shows its dialog the first times only;
returns whether they are granted.

## AndroidPluginError <Badge type="info" text="attribute" /> {#pytauri_wheel-android-androidpluginerror}

```python
AndroidPluginError = MobilePluginError
```
