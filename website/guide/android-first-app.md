# Your First Android App

We will make **Water**: an app that counts the glasses of water you drink. It vibrates when you tap the
button, and a notification congratulates you. You need the [Android tools](android-install.md), and a phone or an
emulator that is connected.

You can copy and paste everything. Allow 20 minutes.

## 1. Create the project

In a terminal, go to the folder where you keep your projects, then:

```sh
uvx pytauri-next-cli new water -m npm -t vanilla-ts --identifier com.example.water -y
cd water
npm install
uv sync
```

- `water` is the name of the app;
- `vanilla-ts` is the simplest page: no framework. React, Vue and Svelte work the same way;
- `com.example.water` is the **identifier**: the unique name of your app in the world. For a real app, use a
  site or a name of yours, like `com.ada-lovelace.water`. It can never change once the app is published.

Three files matter:

| File | What it is |
| --- | --- |
| `src-python/water/__init__.py` | the Python code |
| `src/main.ts` | the page |
| `src-python/water/app.toml` | the settings of the app |

## 2. Run it on the phone

```sh
uv run pytauri-next android dev
```

**The first time takes a few minutes**: it downloads Gradle, Python for Android and some libraries. The next
times, a few seconds. At the end you see:

```text
[pytauri-next] started com.example.water on 24021FDA
[pytauri-next] r: restart the app   q: quit   h: help   b: build the APK again
```

The app is on your phone, with a clock that comes from Python. **Leave this terminal open**: it sends each change
to the phone. Open the project in your editor (VS Code, for example).

::: details It does not start?
The last line of the terminal says why. [Help with Android](android-help.md) explains the usual errors.
:::

## 3. Write the Python code

Replace **all** of `src-python/water/__init__.py` with:

```python
"""Water: count the glasses of water of the day."""

from datetime import date

from pydantic import BaseModel
from pytauri_utils.store import Store
from pytauri_wheel import AppHandle, Commands, run

commands = Commands()
store = Store()  # a small file on the phone, to remember

GOAL = 8


class Today(BaseModel):
    """What the page shows."""

    glasses: int
    goal: int


def read(app_handle: AppHandle) -> int:
    """The glasses of today; 0 if nothing was saved yet."""
    return store.get(app_handle, "water.json", date.today().isoformat()) or 0


@commands.command()
async def today(app_handle: AppHandle) -> Today:
    """Asked by the page when it opens."""
    return Today(glasses=read(app_handle), goal=GOAL)


@commands.command()
async def drink(app_handle: AppHandle) -> Today:
    """One more glass."""
    glasses = read(app_handle) + 1
    store.set(app_handle, "water.json", date.today().isoformat(), glasses)
    return Today(glasses=glasses, goal=GOAL)


def main() -> int:
    """Start the app."""
    return run(commands)
```

Each function with `@commands.command()` can be called by the page. That is the whole idea: the page shows,
Python works.

## 4. Write the page

Replace **all** of `src/main.ts` with:

```ts
import * as api from "./client/apiClient";
import "./style.css";

document.querySelector<HTMLDivElement>("#app")!.innerHTML = `
  <main>
    <h1>Water</h1>
    <p id="count">...</p>
    <progress id="bar" max="8" value="0"></progress>
    <button id="drink">I drank a glass</button>
  </main>
`;

const count = document.querySelector<HTMLParagraphElement>("#count")!;
const bar = document.querySelector<HTMLProgressElement>("#bar")!;

function show({ glasses, goal }: { glasses: number; goal: number }) {
  count.textContent = `${glasses} / ${goal} glasses`;
  bar.max = goal;
  bar.value = glasses;
}

document.querySelector("#drink")!.addEventListener("click", async () => {
  show(await api.drink());
});

show(await api.today());
```

`api.drink()` calls the Python function `drink`. PyTauri writes `src/client/apiClient.ts` for you: your editor
knows the names and the types.

Then replace **all** of `src/style.css` with:

```css
:root {
  color-scheme: light dark;
  font: 18px/1.5 system-ui, sans-serif;
}
body {
  margin: 0;
}
main {
  display: grid;
  gap: 1rem;
  padding: 2rem 1.25rem;
  text-align: center;
}
progress {
  width: 100%;
  height: 1.5rem;
}
button {
  min-height: 3.5rem; /* easy to touch */
  border: 0;
  border-radius: 1rem;
  background: #1e6fd9;
  color: white;
  font: inherit;
  font-weight: 600;
}
```

Save the files and look at the phone: the app has changed. Tap the button: the number goes up. Close the app,
open it again: it remembers.

::: tip Did you see it change by itself?
That is [hot reload](android-dev.md). Try it: change `GOAL = 8` to `GOAL = 6`, save, then tap the button.
:::

## 5. Vibrate

What a phone can do is grouped in [plugins](phone.md), and each one is turned on in `app.toml`. Add these lines at
the **end** of `src-python/water/app.toml`, and save:

```toml
[plugins.device]
[plugins.notification]
```

The terminal says that it builds the APK again: a new plugin needs it. Wait for `restarting` (about a minute).

In `src-python/water/__init__.py`, add an import under the others:

```python
from pytauri_wheel import device, notifications
```

Then make `drink` vibrate, and congratulate:

```python
@commands.command()
async def drink(app_handle: AppHandle) -> Today:
    """One more glass."""
    glasses = read(app_handle) + 1
    store.set(app_handle, "water.json", date.today().isoformat(), glasses)
    await device.vibrate(40)
    if glasses == GOAL:
        await notifications.show("Well done!", f"{GOAL} glasses today")
    return Today(glasses=glasses, goal=GOAL)
```

Save, and tap: the phone vibrates (an emulator cannot). At the goal, Android asks if Water may send notifications,
then shows yours.

On a computer, the same code runs: there is no vibration, and the notification is the one of the system. Try it with
`uv run pytauri-next dev`.

## 6. Keep the app on the phone

`dev` needs your computer. To have a real app, press `q` in the terminal, then:

```sh
uv run pytauri-next android run --release
```

Unplug the phone: Water is there, with its icon, and works alone.

::: warning If it says "signed with another key"
Remove the app from the phone first, as the message says. It happens when a version made on another computer is
installed.
:::

## What you have learned

- The page calls Python functions: `api.drink()`.
- `android dev` shows your changes at once; `android run --release` puts the app on the phone.
- A plugin in `app.toml` gives your app a feature of the phone.

**Next:** remind the user to drink every hour, even when the app is closed. That is
[the background](android-background.md). Or give your app [its icon and its name](android-customize.md).
