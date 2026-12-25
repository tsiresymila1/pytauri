# Dev mode, for an agent

`uv run pytauri-next dev` (computer), `android dev` (phone or emulator) and `ios dev` (simulator or iPhone, on a Mac) work the same way: they run until
they are stopped, and follow the files.

## Run it without blocking

Start it in the background with its output in a file and its input open, so that you can press its keys:

```bash
mkfifo /tmp/dev-keys
(tail -f /dev/null > /tmp/dev-keys &)                 # keeps the input open
uv run pytauri-next android dev < /tmp/dev-keys > /tmp/dev.log 2>&1 &
until grep -qE "watching|error:" /tmp/dev.log; do sleep 1; done   # the first Android build takes minutes
echo r > /tmp/dev-keys                                # r: restart, b: build the APK again, q: quit
```

Stop it with `q`, not with `kill -9`. If the user already runs it, do not start a second one: edit the files, and ask them for its
output.

## After each edit, read the log

| Line | Meaning |
|---|---|
| `hot reloaded my_app.api` | the new code runs |
| `nothing to reload` | only comments changed, or the app does not import this file |
| `file.py:12: ... The app goes on with the previous code` | syntax error, nothing was sent |
| `hot reload failed` with a traceback | the new code raised; the previous one goes on |
| `` `main` already ran `` | press `r`: `main()`, `setup`, `lifespan` run once |
| `app crashed (exit code N)` | it cannot start: fix, save, it starts again |
| `the dependencies changed` / `on the device: ...` | after `uv add` |
| `Kotlin`, `built ... .apk` | the APK was built again |

`print()` and `logging` of Python, and `console.*` of the page (Android), are in the same log. In dev, an uncaught error of a command, of a
background task or of a reload also covers the app with a **red screen**: it shows the error and its line, and goes away when the code is
fixed. It does not exist in a built app: still handle errors with `InvokeException`.

## What a hot reload does

- Only the changed statements run again, and what uses them at module level, in the other modules too. The other globals **keep their
  value**: do not add code to save state for a reload.
- A changed function with `@commands.command()` is registered again. The tasks of `run(background=[...])` restart.
- Running coroutines and services keep their old code until `r`.
- To close what a changed line replaces, define `__hot_reload__(previous: dict)` in the module.
- A SQLAlchemy model or a class registered twice may fail to reload: press `r`.

## See the app

```bash
adb exec-out screencap -p > /tmp/screen.png                      # Android: then look at the picture
xcrun simctl io booted screenshot /tmp/screen.png                # iOS simulator
adb logcat -d -v brief python:V pytauri:V AndroidRuntime:E '*:S'  # logs of a release build
```

`adb` is in `platform-tools`, in the SDK shown by `pytauri-next info`. On a computer you cannot see the window: test the commands
(`pytauri-next test`), and ask the user what they see.

## Check before you say that it works

1. `uv run pytauri-next test` and `npx tsc --noEmit`
2. the log of `dev` has no traceback after your last edit
3. for Android: `uv run pytauri-next android run --release --no-logs`, then the log and a screenshot. A release is not the same as `dev`:
   bytecode only, no dev server, the `csp` of `app.toml` applies.
