# Files & Assets

Where to put the files an app needs, and how to show files from the disk.

## Images, fonts, styles of the frontend

They belong to the frontend, as in any Vite project: import them from `src/`, or put
them in `public/`.

```ts
import logo from "./assets/logo.svg"; // bundled, with a hashed name
document.querySelector("img")!.src = logo;
// public/sound.mp3 is served as /sound.mp3
new Audio("/sound.mp3").play();
```

`pytauri-next build` builds the frontend into the Python package (`frontend/`), and the
app serves it from there: nothing to configure.

## Data files of the Python code

Files inside the package (`src-python/my_app/`) ship with the app: models, JSON,
templates, a default database... Read them next to the module:

```python
from pathlib import Path

DATA = Path(__file__).parent / "data"
words = (DATA / "words.json").read_text("utf-8")
```

Installed apps are read-only: write the user's files to `Manager.path(app_handle)`
directories (`app_data_dir()`, `app_config_dir()`...), not next to the code.

## Show a file of the disk in the page

A downloaded video, a picture the user picked, a cover in the app data: the page cannot
open `file://` paths, but `convertFileSrc()` turns a path into a URL the app serves.

```toml
# app.toml: allow it, for these directories only
[app.security.assetProtocol]
enable = true
scope = ["$DOWNLOAD/**", "$APPDATA/covers/**"]
```

```ts
import { convertFileSrc } from "pytauri-next";

video.src = convertFileSrc(path); // e.g. a path returned by a Python command
```

The page gets nothing outside `scope`: a file elsewhere answers 403, and so does every
file while `enable` is not set. Scopes use the variables of Tauri's path API:
`$DOWNLOAD`, `$APPDATA`, `$APPCONFIG`, `$APPLOCALDATA`, `$PICTURE`, `$VIDEO`, `$HOME`...
Keep them as narrow as the app needs.

!!! tip "Needs pytauri-next-wheel 0.9.13"
    Older wheels are built without this protocol: the URL fails to load.

To send a file's content through Python instead (any size, no configuration), return
`bytes` from a command: the frontend gets an `ArrayBuffer`. See
[Commands](calling-python.md).
