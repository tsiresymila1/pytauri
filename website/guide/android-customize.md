# Name, Icon, Colors

Almost everything is in `src-python/my_app/app.toml`. After a change, run `android dev` or `android run` again.

## The name

```toml
productName = "Water"
```

It is the text under the icon.

## The identifier

```toml
identifier = "com.ada-lovelace.water"
```

The unique name of your app: letters, digits, dots, and at least two parts. Android writes `_` instead of `-`.
**Choose it before you publish**: with another identifier, it is another app, without the data of the first.

## The version

```toml
version = "1.2.0"
```

Three numbers. Google Play wants a **higher** one each time. It orders them by a whole number, that PyTauri computes:
`1.2.0` gives `1002000`.

## The icon

Make a square picture, 1024 × 1024, PNG, with its drawing in the middle: phones cut the corners, often in a circle.
Then:

```sh
uv run pytauri-next icon my-icon.png
```

It makes the icons of all the systems. The background of the Android icon is white; another color is in
`src-android/app/src/main/res/values/colors.xml`.

## The colors at the top and at the bottom

```toml
[[app.windows]]
title = "Water"
backgroundColor = "#1b2a49"
```

This color fills the bars of the system, and the screen while the app opens. Use the background of your page, so that
nothing flashes. The time and the battery become white or black by themselves.

## The size of the page

Your page is between the bars, and above the keyboard: there is nothing to do. Keep this line in `index.html`, or
everything is tiny:

```html
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
```

Some advice for a page that is good to touch:

- buttons at least 48 px high;
- text at least 16 px, or the phone zooms in when the user writes;
- no information that needs the mouse over it.

For a game or a video, hide the bars, and choose how the phone is held:

```toml
# pyproject.toml
[tool.pytauri-next.android]
fullscreen = true          # no bars; the screen stays on
orientation = "landscape"  # or "portrait"; without it, the page turns with the phone
```

The user swipes from an edge to see the bars for a moment.

To keep the bars, but draw your page under them (a map, a photo):

```toml
[tool.pytauri-next.android]
edge-to-edge = true
```

In both cases, add `viewport-fit=cover` to the `content` of the viewport line above, and leave room yourself for the
camera hole and the bars, in CSS:

```css
.controls {
  padding-top: env(safe-area-inset-top);
  padding-bottom: env(safe-area-inset-bottom);
}
```

### While the app runs

The settings above are those of the start. To change them later, from the page:

```ts
import { setBars, setFullscreen, setOrientation } from "pytauri-next/screen";

document.documentElement.dataset.theme = "dark";
await setBars();                    // the bars take the background of the page
await setBars("#17191c");           // or a color; `null`: the one of the start

await setFullscreen(true);          // hide the bars; the screen stays on
await setOrientation("landscape");  // or "portrait", or "auto"
```

or from Python:

```python
from pytauri_wheel import screen

await screen.set_bars("#17191c")  # `None`: the color of the start
await screen.set_fullscreen(True)
await screen.set_orientation("landscape")
```

There is nothing to add to `app.toml`. If your app has its own button for the dark theme, call `setBars()` after each
change: Android only knows the theme of the phone.

On a computer, `setFullscreen` works too, and the two others do nothing. On an iPhone, none of them does anything yet.

::: tip Versions
pytauri-next-wheel 0.9.22, and `pytauri-next` 0.4.0 for the page.
:::

## The Back button

It goes to the previous page if there is one, else to the home screen; your app stays ready. With a page that has several
screens, use the history of the browser, so that Back works: a router (React Router, Vue Router...) does it.

## The folder `src-android`

It is made the first time. **Add it to git**, but do not write in `src-android/.pytauri/`: it is made again each time.

| You want to | File |
| --- | --- |
| Add a permission by hand | in the same file, `<uses-permission android:name="..." />` |
| Change the icon of notifications | `app/src/main/res/drawable/ic_notification.xml` |

Something went wrong? Delete `src-android`: the next command makes it again. You only lose what you wrote in it.
