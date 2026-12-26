---
outline: [2, 3]
---

# pytauri.ffi.path

[tauri::path](https://docs.rs/tauri/latest/tauri/path/index.html)

## PathResolver <Badge type="info" text="class" /> {#pytauri-ffi-path-pathresolver}

```python
class PathResolver
```

[tauri::path::PathResolver](https://docs.rs/tauri/latest/tauri/path/struct.PathResolver.html)

**Examples**

```python
from pathlib import Path
from typing import Union

from pytauri import App, AppHandle, Manager
from pytauri.path import PathResolver
from pytauri.webview import WebviewWindow


def get_resource_dir(manager: Union[App, AppHandle, WebviewWindow]) -> Path:
    path_resolver: PathResolver = Manager.path(manager)
    return path_resolver.resource_dir()
```

### audio_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-audio_dir}

```python
def audio_dir() -> Path
```

### cache_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-cache_dir}

```python
def cache_dir() -> Path
```

### config_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-config_dir}

```python
def config_dir() -> Path
```

### data_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-data_dir}

```python
def data_dir() -> Path
```

### local_data_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-local_data_dir}

```python
def local_data_dir() -> Path
```

### desktop_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-desktop_dir}

```python
def desktop_dir() -> Path
```

### document_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-document_dir}

```python
def document_dir() -> Path
```

### download_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-download_dir}

```python
def download_dir() -> Path
```

### executable_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-executable_dir}

```python
def executable_dir() -> Path
```

### font_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-font_dir}

```python
def font_dir() -> Path
```

### home_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-home_dir}

```python
def home_dir() -> Path
```

### picture_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-picture_dir}

```python
def picture_dir() -> Path
```

### public_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-public_dir}

```python
def public_dir() -> Path
```

### runtime_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-runtime_dir}

```python
def runtime_dir() -> Path
```

### template_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-template_dir}

```python
def template_dir() -> Path
```

### video_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-video_dir}

```python
def video_dir() -> Path
```

### resource_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-resource_dir}

```python
def resource_dir() -> Path
```

### app_config_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-app_config_dir}

```python
def app_config_dir() -> Path
```

### app_data_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-app_data_dir}

```python
def app_data_dir() -> Path
```

### app_local_data_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-app_local_data_dir}

```python
def app_local_data_dir() -> Path
```

### app_cache_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-app_cache_dir}

```python
def app_cache_dir() -> Path
```

### app_log_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-app_log_dir}

```python
def app_log_dir() -> Path
```

### temp_dir <Badge type="info" text="method" /> {#pytauri-ffi-path-pathresolver-temp_dir}

```python
def temp_dir() -> Path
```
