# Phone

The gyroscope, the battery and the camera of Android, from Python: a
[pytauri-next](https://github.com/tsiresymila1/pytauri) example of
[Kotlin plugins](https://pytauri-next.vercel.app/guide/android#camera-sensors-kotlin-plugins).

```sh
npm install
uv sync
uv run pytauri-next android dev
```

- `src-python/phone/sensors`: a stream of events, stopped while the app is hidden
- `src-python/phone/camera`: a permission, the camera app, then the picture drawn by Pillow
- each has its Kotlin in `android/`, next to the Python that calls it

It needs the version of `pytauri-next-wheel` after 0.9.16 (`pytauri_wheel.android`).
