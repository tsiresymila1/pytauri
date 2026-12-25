# Write Swift

You need this page only if the iPhone does something that [PyTauri does not give yet](phone.md#the-list): NFC, Bluetooth,
the contacts... Swift is the language of the iPhone. You write a small class, and Python calls it. It is the twin of
[Write Kotlin](android-kotlin.md).

## Example: the volume of the phone

**1. Two files** in your Python package, in a folder that is named `ios`:

```text
src-python/my_app/
├── __init__.py
└── volume/
    ├── __init__.py
    ├── android/            the same for Android, if you want both
    └── ios/
        ├── plugin.toml
        └── VolumePlugin.swift
```

`plugin.toml` says what the plugin is:

```toml
name = "volume"
class = "VolumePlugin"
```

`VolumePlugin.swift` is the code:

```swift
import AVFoundation

final class VolumePlugin: Plugin {
  override func setup() {
    command("get") { _ in
      let session = AVAudioSession.sharedInstance()
      try session.setActive(true)
      return Double(session.outputVolume)
    }
  }
}
```

**2. Call it from Python:**

```python
from pytauri_wheel.mobile import MobilePlugin

volume = MobilePlugin("volume")


@commands.command()
async def get_volume() -> float:
    return await volume.call("get")
```

**3.** `ios dev` sees the new file, and builds the app again. That is all.

## Arguments, answers, errors

```python
await plugin.call("greet", {"name": "Ada", "times": 2})
```

```swift
command("greet") { call in
  let name = try call.string("name")
  let times = try call.int("times", 1)  // 1 if Python does not give it
  if times < 1 { throw PluginError("times must be 1 or more") }
  return ["text": String(repeating: "Hello \(name) ", count: times)]
}
```

- `call.string`, `int`, `double`, `bool`, `strings`; `call.args` has them all;
- **the answer** is `nil`, a boolean, a number, a string, a dictionary or an array;
- **an error** becomes a `MobilePluginError` in Python, with its message.

A command runs on the main thread, where iOS wants the views to be. For what is slow, `await` it: the app goes on.

```swift
command("download") { call in
  let (data, _) = try await URLSession.shared.data(from: URL(string: try call.string("url"))!)
  return data.count
}
```

## Send events to Python

```swift
command("watch") { call in
  let timer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in
    call.send(["battery": UIDevice.current.batteryLevel])
  }
  call.onClose { timer.invalidate() }  // Python no longer listens
  return nil
}
```

```python
async with plugin.stream("watch") as events:
    async for event in events:
        print(event["battery"])
```

## A permission

iOS asks the user, with a sentence that must be in the app. Without it, iOS **closes the app**. Write it in `plugin.toml`:

```toml
[info]
NSContactsUsageDescription = "To invite your friends."
```

Everything in `[info]` goes to the `Info.plist` of the app. Then ask, with the function of Apple for this permission:

```swift
command("count") { _ in
  let store = CNContactStore()  // `import Contacts`, at the top of the file
  guard try await store.requestAccess(for: .contacts) else { throw PluginError("contacts are not allowed") }
  var count = 0
  try store.enumerateContacts(with: CNContactFetchRequest(keysToFetch: [])) { _, _ in count += 1 }
  return count
}
```

## Show a screen

```swift
command("page") { [unowned self] call in
  let page = SFSafariViewController(url: URL(string: try call.string("url"))!)
  try viewController.present(page, animated: true)
  return nil
}
```

`viewController` is the screen on top. A plugin also has `onLaunch()`, `onResume()` and `onPause()`, to override.

## A plugin for several apps

```sh
uvx pytauri-next-cli plugin new volume --mobile
```

makes a Python package with a side in Kotlin, a side in Swift, and tests. Install it in an app with `uv add`.

::: tip On the other systems
`IS_IOS`, `IS_ANDROID` and `IS_MOBILE`, in `pytauri_wheel.mobile`, say where the app runs. On a computer, `call()` raises
a `MobilePluginError`.
:::
