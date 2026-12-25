import PytauriHost

MainActor.assumeIsolated {
  // the plugins first: iOS wants some of them ready before the app is launched
  Bridge.attach(pytauriPlugins)
  showFailure(String(cString: pytauri_start()))
}
