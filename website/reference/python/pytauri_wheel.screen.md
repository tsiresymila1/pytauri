---
outline: [2, 3]
---

# pytauri_wheel.screen

The screen of a phone: the color of its bars, fullscreen, orientation.

```python
from pytauri_wheel import screen

await screen.set_bars("#17191c")
await screen.set_fullscreen(True)
await screen.set_orientation("landscape")
```

The page can do it too, without a command of the app:

```ts
import { setBars, setFullscreen, setOrientation } from "pytauri-next/screen";

await setBars(); // the background of the page, after a change of theme
```

These settings last until the app is closed. Those of its start are in `app.toml`
(`backgroundColor` of the window) and in `[tool.pytauri-next.android]` of `pyproject.toml`
(`fullscreen`, `orientation`). Nothing to enable in `app.toml`.

For now on Android; on a computer, `set_fullscreen` changes the windows of the app. The
others do nothing there, and none of them does on an iPhone.

## Orientation <Badge type="info" text="attribute" /> {#pytauri_wheel-screen-orientation}

```python
Orientation = Literal['auto', 'portrait', 'landscape']
```

`auto`: the page turns with the phone.

## set_bars <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-screen-set_bars}

```python
async def set_bars(color: Optional[str]) -> None
```

Paint the bars of the system, `#rrggbb`; their icons become white or black.

`None`: as at the start of the app.

## set_fullscreen <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-screen-set_fullscreen}

```python
async def set_fullscreen(on: bool) -> None
```

Hide the bars of the system, and keep the screen on (games, videos).

A swipe from an edge shows them for a moment. The page then has the whole screen: it
leaves room for the camera itself (`env(safe-area-inset-top)` in its CSS).

## set_orientation <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-screen-set_orientation}

```python
async def set_orientation(orientation: Orientation) -> None
```

Choose how the phone is held.
