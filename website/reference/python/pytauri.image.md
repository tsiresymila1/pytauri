---
outline: [2, 3]
---

# pytauri.image

[tauri::image](https://docs.rs/tauri/latest/tauri/image/index.html)

## Image <Badge type="info" text="class" /> {#pytauri-image-image}

```python
class Image
```

**Bases:** `_Image`

[tauri::image::Image](https://docs.rs/tauri/latest/tauri/image/struct.Image.html)

### from_pil <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri-image-image-from_pil}

```python
def from_pil(image: PILImage.Image) -> Self
```

Creates a new image using the provided `PIL` image.

The original `tauri::image::Image::from_bytes` only supports `.ico` and `.png` formats.
But this method supports **all formats supported by `PIL`**.

::: info
`Tauri` requires images to be in `RGBA` mode.
If the provided image is not in `RGBA` mode, it will be converted to `RGBA` mode as a copy.
:::


### from_bytes <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri-image-image-from_bytes}

```python
def from_bytes(bytes_: Union[bytes, bytearray, memoryview], /) -> Self
```

Create an image from bytes.

This method calls [`pytauri.image.Image.from_pil`](/reference/python/pytauri.image#pytauri-image-image-from_pil) internally.

### from_path <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri-image-image-from_path}

```python
def from_path(path: Union[str, bytes, PathLike[str], PathLike[bytes]], /) -> Self
```

Create an image from a file path.

This method calls [`pytauri.image.Image.from_pil`](/reference/python/pytauri.image#pytauri-image-image-from_pil) internally.
