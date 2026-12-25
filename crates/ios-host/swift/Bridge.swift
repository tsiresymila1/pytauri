import PytauriHost
import UIKit

/// What Python calls: finds the plugin and its command.
enum Bridge {
  @MainActor private static var plugins: [String: Plugin] = [:]
  private static let lock = NSLock()
  private nonisolated(unsafe) static var calls: [Int64: Call] = [:]

  /// `types`: the plugins of the app, by their names (generated from their `plugin.toml`).
  @MainActor static func attach(_ types: [String: Plugin.Type]) {
    for (name, type) in types {
      let plugin = type.init()
      plugins[name] = plugin
      plugin.setup()
    }
    let center = NotificationCenter.default
    center.addObserver(forName: UIApplication.didFinishLaunchingNotification, object: nil, queue: nil) { _ in
      MainActor.assumeIsolated { plugins.values.forEach { $0.onLaunch() } }
    }
    center.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { _ in
      MainActor.assumeIsolated { plugins.values.forEach { $0.onResume() } }
    }
    center.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { _ in
      MainActor.assumeIsolated { plugins.values.forEach { $0.onPause() } }
    }
    pytauri_set_bridge(
      { plugin, command, args, id in
        strdup(Bridge.call(String(cString: plugin), String(cString: command), String(cString: args), id))
      },
      { id in Bridge.close(id) })
  }

  /// On a thread of Python, which waits for the answer.
  private static func call(_ plugin: String, _ command: String, _ args: String, _ id: Int64) -> String {
    let parsed = (try? JSONSerialization.jsonObject(with: Data(args.utf8))) as? [String: Any]
    let call = Call(args: parsed ?? [:], id: id)
    if id != 0 { lock.withLock { calls[id] = call } }
    let done = DispatchSemaphore(value: 0)
    nonisolated(unsafe) var answer = ""
    Task { @MainActor in
      do {
        answer = "{\"ok\":\(encode(try await run(plugin, command, call)))}"
      } catch {
        if id != 0 { close(id) }
        answer = "{\"error\":\(encode(error.localizedDescription))}"
      }
      done.signal()
    }
    if Thread.isMainThread {  // `call_sync` in `setup`: the command needs this thread
      while done.wait(timeout: .now()) == .timedOut {
        RunLoop.main.run(mode: .default, before: Date(timeIntervalSinceNow: 0.01))
      }
    } else {
      done.wait()
    }
    return answer
  }

  @MainActor private static func run(_ name: String, _ command: String, _ call: Call) async throws -> Any? {
    guard let plugin = plugins[name] else {
      let known = plugins.keys.sorted().joined(separator: ", ")
      throw PluginError("no iOS plugin `\(name)` in this app, which has: \(known)")
    }
    guard let run = plugin.commands[command] else {
      throw PluginError("no command `\(command)` in \(type(of: plugin))")
    }
    return try await run(call)
  }

  /// Python no longer listens to the events of the call `id`.
  private static func close(_ id: Int64) {
    guard let call = lock.withLock({ calls.removeValue(forKey: id) }) else { return }
    DispatchQueue.main.async { call.close() }
  }
}
