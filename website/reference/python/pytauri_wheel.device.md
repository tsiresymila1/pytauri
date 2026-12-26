---
outline: [2, 3]
---

# pytauri_wheel.device

The phone, or the computer: battery, network, vibration, flashlight, share sheet.

```toml
# app.toml
[plugins.device]
```

```python
from pytauri_wheel import device

if (battery := await device.battery()) and battery.level < 0.2:
    ...
await device.vibrate(30)
await device.share(path=report)
```

What a device does not have raises
[MobilePluginError](/reference/python/pytauri_wheel.mobile#pytauri_wheel-mobile-mobilepluginerror) on a phone. On a computer, the
functions that only make sense on a phone do nothing, but `share()`, which raises
`NotImplementedError`.

## BatteryState <Badge type="info" text="class" /> {#pytauri_wheel-device-batterystate}

```python
BatteryState(level: float, charging: bool)
```

The state of the battery.

### level <Badge type="info" text="attribute" /> {#pytauri_wheel-device-batterystate-level}

```python
level: float
```

From 0 to 1.

### charging <Badge type="info" text="attribute" /> {#pytauri_wheel-device-batterystate-charging}

```python
charging: bool
```

## DeviceInfo <Badge type="info" text="class" /> {#pytauri_wheel-device-deviceinfo}

```python
DeviceInfo(model: str, system: str, version: str, language: str)
```

What the app runs on.

### model <Badge type="info" text="attribute" /> {#pytauri_wheel-device-deviceinfo-model}

```python
model: str
```

### system <Badge type="info" text="attribute" /> {#pytauri_wheel-device-deviceinfo-system}

```python
system: str
```

`Android`, `iOS`, `Darwin`, `Windows` or `Linux`.

### version <Badge type="info" text="attribute" /> {#pytauri_wheel-device-deviceinfo-version}

```python
version: str
```

### language <Badge type="info" text="attribute" /> {#pytauri_wheel-device-deviceinfo-language}

```python
language: str
```

Like `fr-FR`.

## battery <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-battery}

```python
async def battery() -> Optional[BatteryState]
```

The battery; `None` on a computer, and in the iOS simulator.

## info <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-info}

```python
async def info() -> DeviceInfo
```

The device and its system.

## keep_awake <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-keep_awake}

```python
async def keep_awake(on: bool) -> None
```

Keep the screen on while the app is shown.

## network <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-network}

```python
async def network() -> Optional[Literal['wifi', 'cellular', 'other']]
```

How the device reaches the internet; `None` without. `other` on a computer.

## share <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-share}

```python
async def share(
    text: Optional[str] = None,
    *,
    path: Optional[Union[str, PathLike[str]]] = None,
    mime: Optional[str] = None,
) -> None
```

Send a text or a file to another app, that the user chooses.

## torch <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-torch}

```python
async def torch(on: bool) -> None
```

Turn the flashlight on or off.

## vibrate <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-device-vibrate}

```python
async def vibrate(milliseconds: int = 50) -> None
```

Vibrate; an iPhone only has a short and a long vibration.
