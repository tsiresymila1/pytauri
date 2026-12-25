# Phone

What a phone can do, from Python only: the gyroscope, the camera, notifications with buttons, a service
that goes on when the app is closed, and an hourly reminder. A
[pytauri-next](https://github.com/tsiresymila1/pytauri) example of
[Phone Features](https://pytauri-next.vercel.app/guide/phone).

```sh
npm install
uv sync
uv run pytauri-next android dev   # or, on a Mac: ios dev
```

Everything is in `src-python/phone/__init__.py`. "Start a walk" counts 30 seconds: close the app, its
notification goes on, then "Walk again" opens it.

On an iPhone, iOS stops the walk some seconds after you leave the app.

It needs `pytauri-next-wheel` 0.9.19 and `pytauri-next-cli` 0.9.12; 0.9.20 and 0.9.13 for iOS.
