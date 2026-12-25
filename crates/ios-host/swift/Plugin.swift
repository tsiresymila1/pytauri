import PytauriHost
import UIKit

/// An error for Python: `MobilePluginError`.
struct PluginError: LocalizedError {
  let message: String

  init(_ message: String) { self.message = message }

  var errorDescription: String? { message }
}

/// The arguments of a command, and its events.
final class Call: @unchecked Sendable {
  /// A JSON object: strings, numbers, booleans, `[Any]`, `[String: Any]`.
  let args: [String: Any]
  private let id: Int64
  private let lock = NSLock()
  private var cleanups: [() -> Void] = []
  private var closed = false

  init(args: [String: Any], id: Int64) {
    self.args = args
    self.id = id
  }

  private func get<T>(_ name: String, _ fallback: T?) throws -> T {
    if let value = args[name], !(value is NSNull) {
      if let value = value as? T { return value }
      throw PluginError("the argument `\(name)` has the wrong type")
    }
    if let fallback { return fallback }
    throw PluginError("missing argument `\(name)`")
  }

  func string(_ name: String, _ fallback: String? = nil) throws -> String { try get(name, fallback) }

  func int(_ name: String, _ fallback: Int? = nil) throws -> Int { try get(name, fallback) }

  func double(_ name: String, _ fallback: Double? = nil) throws -> Double { try get(name, fallback) }

  func bool(_ name: String, _ fallback: Bool? = nil) throws -> Bool { try get(name, fallback) }

  func strings(_ name: String) -> [String] { args[name] as? [String] ?? [] }

  /// Send an event to Python: `on_event`, or `async for` over `stream()`. From any thread.
  func send(_ event: Any?) {
    guard id != 0, !lock.withLock({ closed }) else { return }
    pytauri_event(id, encode(event))
  }

  /// What to do when Python no longer listens to the events: stop a sensor...
  func onClose(_ cleanup: @escaping () -> Void) {
    let now = lock.withLock {
      if !closed { cleanups.append(cleanup) }
      return closed
    }
    if now { cleanup() }
  }

  func close() {
    let todo = lock.withLock {
      closed = true
      defer { cleanups = [] }
      return cleanups
    }
    todo.forEach { $0() }
  }
}

/// The base of the plugins, named in `plugin.toml`: `setup()` declares its commands.
///
/// ```swift
/// final class Flashlight: Plugin {
///   override func setup() {
///     command("level") { call in 0.5 }
///   }
/// }
/// ```
@MainActor
class Plugin: NSObject {
  typealias Command = @MainActor (Call) async throws -> Any?
  fileprivate(set) var commands: [String: Command] = [:]

  required override nonisolated init() {}

  /// Declare the commands. It runs before the app is launched: no window yet.
  func setup() {}

  /// The app is launched; there is no window yet.
  func onLaunch() {}

  /// The app is shown again.
  func onResume() {}

  /// The app is hidden.
  func onPause() {}

  /// `await MobilePlugin("name").call("command", {...})` runs `run`, on the main thread. It can
  /// `await`. What it returns is the answer: `nil`, a boolean, a number, a string, a dictionary
  /// or an array of these. An error becomes a `MobilePluginError`.
  final func command(_ name: String, _ run: @escaping Command) { commands[name] = run }

  /// The one on top, to present another.
  var viewController: UIViewController {
    get throws {
      let windows = UIApplication.shared.connectedScenes
        .compactMap { ($0 as? UIWindowScene)?.windows }.joined()
      let window = windows.first(where: \.isKeyWindow) ?? windows.first
      guard var top = window?.rootViewController else { throw PluginError("the app is not open") }
      while let next = top.presentedViewController { top = next }
      return top
    }
  }
}

/// JSON of a value given by a plugin.
func encode(_ value: Any?) -> String {
  let data = try? JSONSerialization.data(withJSONObject: json(value), options: .fragmentsAllowed)
  return data.flatMap { String(data: $0, encoding: .utf8) } ?? "null"
}

private func json(_ value: Any?) -> Any {
  switch value {
  case nil, is Void: return NSNull()
  case let value as [String: Any?]: return value.mapValues(json)
  case let value as [Any?]: return value.map(json)
  case let value as NSNumber: return value.doubleValue.isFinite ? value : NSNull()
  case let value as String: return value
  case let value as NSNull: return value
  case let value?:
    // an optional inside of `Any`
    let mirror = Mirror(reflecting: value)
    if mirror.displayStyle == .optional { return json(mirror.children.first?.value) }
    return String(describing: value)
  }
}
