---
outline: [2, 3]
---

# pytauri.ffi.window

[tauri::window](https://docs.rs/tauri/latest/tauri/window/index.html)

## Effect <Badge type="info" text="class" /> {#pytauri-ffi-window-effect}

```python
class Effect
```

**Bases:** `Enum`

[tauri::window::Effect](https://docs.rs/tauri/latest/tauri/window/enum.Effect.html)

### AppearanceBased <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-appearancebased}

```python
AppearanceBased = auto()
```

### Light <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-light}

```python
Light = auto()
```

### Dark <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-dark}

```python
Dark = auto()
```

### MediumLight <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-mediumlight}

```python
MediumLight = auto()
```

### UltraDark <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-ultradark}

```python
UltraDark = auto()
```

### Titlebar <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-titlebar}

```python
Titlebar = auto()
```

### Selection <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-selection}

```python
Selection = auto()
```

### Menu <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-menu}

```python
Menu = auto()
```

### Popover <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-popover}

```python
Popover = auto()
```

### Sidebar <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-sidebar}

```python
Sidebar = auto()
```

### HeaderView <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-headerview}

```python
HeaderView = auto()
```

### Sheet <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-sheet}

```python
Sheet = auto()
```

### WindowBackground <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-windowbackground}

```python
WindowBackground = auto()
```

### HudWindow <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-hudwindow}

```python
HudWindow = auto()
```

### FullScreenUI <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-fullscreenui}

```python
FullScreenUI = auto()
```

### Tooltip <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-tooltip}

```python
Tooltip = auto()
```

### ContentBackground <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-contentbackground}

```python
ContentBackground = auto()
```

### UnderWindowBackground <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-underwindowbackground}

```python
UnderWindowBackground = auto()
```

### UnderPageBackground <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-underpagebackground}

```python
UnderPageBackground = auto()
```

### Mica <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-mica}

```python
Mica = auto()
```

### MicaDark <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-micadark}

```python
MicaDark = auto()
```

### MicaLight <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-micalight}

```python
MicaLight = auto()
```

### Tabbed <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-tabbed}

```python
Tabbed = auto()
```

### TabbedDark <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-tabbeddark}

```python
TabbedDark = auto()
```

### TabbedLight <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-tabbedlight}

```python
TabbedLight = auto()
```

### Blur <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-blur}

```python
Blur = auto()
```

### Acrylic <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effect-acrylic}

```python
Acrylic = auto()
```

## EffectState <Badge type="info" text="class" /> {#pytauri-ffi-window-effectstate}

```python
class EffectState
```

**Bases:** `Enum`

[tauri::window::EffectState](https://docs.rs/tauri/latest/tauri/window/enum.EffectState.html)

### FollowsWindowActiveState <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effectstate-followswindowactivestate}

```python
FollowsWindowActiveState = auto()
```

### Active <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effectstate-active}

```python
Active = auto()
```

### Inactive <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effectstate-inactive}

```python
Inactive = auto()
```

## Effects <Badge type="info" text="class" /> {#pytauri-ffi-window-effects}

```python
class Effects
```

**Bases:** `TypedDict`

[tauri::window::EffectsBuilder](https://docs.rs/tauri/latest/tauri/window/struct.EffectsBuilder.html)

### effects <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effects-effects}

```python
effects: NotRequired[Sequence[Effect]]
```

### state <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effects-state}

```python
state: NotRequired[EffectState]
```

### radius <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effects-radius}

```python
radius: NotRequired[float]
```

### color <Badge type="info" text="attribute" /> {#pytauri-ffi-window-effects-color}

```python
color: NotRequired[Color]
```

## Monitor <Badge type="info" text="class" /> {#pytauri-ffi-window-monitor}

```python
class Monitor
```

[tauri::window::Monitor](https://docs.rs/tauri/latest/tauri/window/struct.Monitor.html)

### name <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-window-monitor-name}

```python
name: Optional[str]
```

### size <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-window-monitor-size}

```python
size: _PhysicalSizeU32
```

### position <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-window-monitor-position}

```python
position: _PhysicalPositionI32
```

### work_area <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-window-monitor-work_area}

```python
work_area: PhysicalRect
```

### scale_factor <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-window-monitor-scale_factor}

```python
scale_factor: float
```

## ProgressBarState <Badge type="info" text="class" /> {#pytauri-ffi-window-progressbarstate}

```python
class ProgressBarState
```

**Bases:** `TypedDict`

[tauri::window::ProgressBarState](https://docs.rs/tauri/latest/tauri/window/struct.ProgressBarState.html)

### status <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstate-status}

```python
status: NotRequired[ProgressBarStatus]
```

### progress <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstate-progress}

```python
progress: NotRequired[int]
```

## ProgressBarStatus <Badge type="info" text="class" /> {#pytauri-ffi-window-progressbarstatus}

```python
class ProgressBarStatus
```

**Bases:** `Enum`

[tauri::window::ProgressBarStatus](https://docs.rs/tauri/latest/tauri/window/enum.ProgressBarStatus.html)

### None_ <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstatus-none_}

```python
None_ = auto()
```

### Normal <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstatus-normal}

```python
Normal = auto()
```

### Indeterminate <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstatus-indeterminate}

```python
Indeterminate = auto()
```

### Paused <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstatus-paused}

```python
Paused = auto()
```

### Error <Badge type="info" text="attribute" /> {#pytauri-ffi-window-progressbarstatus-error}

```python
Error = auto()
```

## TitleBarStyle <Badge type="info" text="class" /> {#pytauri-ffi-window-titlebarstyle}

```python
class TitleBarStyle
```

**Bases:** `Enum`

[tauri::TitleBarStyle](https://docs.rs/tauri/latest/tauri/enum.TitleBarStyle.html)

### Visible <Badge type="info" text="attribute" /> {#pytauri-ffi-window-titlebarstyle-visible}

```python
Visible = auto()
```

### Transparent <Badge type="info" text="attribute" /> {#pytauri-ffi-window-titlebarstyle-transparent}

```python
Transparent = auto()
```

### Overlay <Badge type="info" text="attribute" /> {#pytauri-ffi-window-titlebarstyle-overlay}

```python
Overlay = auto()
```

## Window <Badge type="info" text="class" /> {#pytauri-ffi-window-window}

```python
class Window
```

[tauri::window::Window](https://docs.rs/tauri/latest/tauri/window/struct.Window.html)
