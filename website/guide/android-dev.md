# Work on Your App

```sh
uv run pytauri-next android dev
```

Leave it running while you work. When you save a file, the phone follows.

## What happens when you save

| You change | On the phone | Time |
| --- | --- | --- |
| The page (`src/`) | It updates | less than 1 s |
| Python (`src-python/`) | The new code runs; the page stays as it is | about 1 s |
| `app.toml` | The app restarts | about 2 s |
| A package (`uv add ...`) | It is copied to the phone, then the app restarts | 3 to 15 s |
| A new `[plugins.x]`, or Kotlin | The APK is built again | about 1 min |

A mistake in your code does not break anything: the terminal gives the file and the line, and the phone goes on
with the previous version. Correct it and save again.

## An error? The red screen

When something fails, the whole app becomes **red**, with the error, the file and the line:

```text
Error in a command
ZeroDivisionError: division by zero

water/__init__.py:37 in drink
glasses = read(app_handle) / 0
```

Correct the code and save: the red screen goes away by itself. **Close** hides it, **Copy** copies everything, to ask for help
(or to give it to an [AI agent](ai-agents.md)).

It shows the mistakes in your code, the errors in a command or in a background loop, those of the page, and an app that cannot
start. It exists only in `dev`: your users never see it. For them, [say what is wrong](commands.md#errors) yourself.

## The keys

Click in the terminal, then press:

| Key | |
| --- | --- |
| `r` | **restart the app** from the beginning. Do it when something looks strange |
| `b` | build the APK again |
| `q` | stop |
| `h` | show this help |

## When do I need `r`?

Hot reload replaces your functions, not what is already running. Press `r` after a change in:

- `main()`: the terminal reminds you;
- a [background service](android-background.md) that is running;
- a value that is computed once, when the app starts.

The loops of `run(commands, background=[...])` restart by themselves.
[More about hot reload](../reference/cli.md#hot-reload).

## See what happens

`print()` works: the text appears in the terminal.

```python
@commands.command()
async def drink(app_handle: AppHandle) -> Today:
    print("one more glass")
    ...
```

`console.log()` of the page appears there too. If Python fails, the error is there, with its line.

For the page, there are also the tools of Chrome, on your computer: open `chrome://inspect`, wait for the name of
your app, and click **inspect**. You have the elements, the styles, the console, like for a website.

## Several phones

With a phone and an emulator at the same time, choose. `uv run pytauri-next info` gives their names, in
parentheses:

```sh
uv run pytauri-next android dev --device emulator-5554
```

## The connection is lost

If the cable is unplugged or the Wi-Fi goes away, leave `dev` running. Plug the phone again: the app restarts with
your last changes.

## On the computer first

Most of an app has nothing to do with the phone. `uv run pytauri-next dev` opens it in a window of your computer,
which is faster still. What only exists on a phone does nothing there, or says so: see the
[table](phone.md).

To try the size of a phone on the computer, change the window in `app.toml`:

```toml
[[app.windows]]
title = "Water"
width = 390
height = 800
```
