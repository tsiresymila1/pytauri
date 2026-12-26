---
outline: [2, 3]
---

# pytauri_wheel.sensors

The sensors of a phone, as streams.

```toml
# app.toml
[plugins.sensors]
```

```python
from pytauri_wheel import sensors

async with sensors.watch("gyroscope", rate=60) as values:
    async for x, y, z in values: ...
```

They stop while the app is hidden, to save the battery.

## Kind <Badge type="info" text="attribute" /> {#pytauri_wheel-sensors-kind}

```python
Kind
```

m/s², m/s², rad/s, lux, µT, hPa, cm. The last ones of `light`, `pressure` and `proximity`
have one value; the others x, y and z. An iPhone does not give `light`.

## available <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-sensors-available}

```python
async def available() -> list[Kind]
```

The sensors of the device; none on a computer.

## watch <Badge type="info" text="function" /> {#pytauri_wheel-sensors-watch}

```python
def watch(kind: Kind, *, rate: float = 30) -> AbstractAsyncContextManager[AsyncIterator[list[float]]]
```

The values of a sensor, about `rate` times a second (at most 200).
