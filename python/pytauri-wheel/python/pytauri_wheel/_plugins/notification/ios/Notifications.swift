import UIKit
import UserNotifications

/// `pytauri_wheel.notifications`
final class NotificationPlugin: Plugin, UNUserNotificationCenterDelegate {
  private let center = UNUserNotificationCenter.current()
  private var opened: Call?
  /// Touched before Python listens: the one that started the app.
  private var waiting: [[String: Any?]] = []

  // the touch that starts the app comes just after. Not before: Tauri has its own delegate,
  // that crashes for a notification it does not know
  override func onLaunch() { center.delegate = self }

  override func setup() {
    command("requestPermission") { [center] _ in
      try await center.requestAuthorization(options: [.alert, .sound, .badge])
    }

    // whether it is shown: false if the user does not want notifications
    command("show") { [unowned self] call in
      let status = await center.notificationSettings().authorizationStatus
      if status != .authorized && status != .provisional { return false }
      let content = UNMutableNotificationContent()
      content.title = try call.string("title")
      content.body = try call.string("body")
      content.threadIdentifier = try call.string("channel")
      let important = try call.bool("important")
      if important { content.sound = .default }
      let data = encode(call.args["data"])
      content.userInfo = ["data": data, "important": important]
      if let path = call.args["image"] as? String {
        content.attachments = [try attachment(URL(fileURLWithPath: path))]
      }
      if let actions = call.args["actions"] as? [String: String], !actions.isEmpty {
        content.categoryIdentifier = await category(actions)
      }
      let at = try call.double("at", 0) / 1000 - Date().timeIntervalSince1970
      let trigger = at > 0 ? UNTimeIntervalNotificationTrigger(timeInterval: at, repeats: false) : nil
      let id = String(try call.int("id"))
      try await center.add(UNNotificationRequest(identifier: id, content: content, trigger: trigger))
      return true
    }

    command("cancel") { [center] call in
      let id = String(try call.int("id"))
      center.removePendingNotificationRequests(withIdentifiers: [id])
      center.removeDeliveredNotifications(withIdentifiers: [id])
      return nil
    }

    // the notifications touched, also the one that started the app
    command("opened") { [unowned self] call in
      opened = call
      call.onClose { [weak self] in self?.opened = nil }
      waiting.forEach(call.send)
      waiting = []
      return nil
    }
  }

  /// iOS moves the file: it gets a copy.
  private func attachment(_ file: URL) throws -> UNNotificationAttachment {
    let copy = FileManager.default.temporaryDirectory
      .appendingPathComponent(UUID().uuidString).appendingPathExtension(file.pathExtension)
    try FileManager.default.copyItem(at: file, to: copy)
    return try UNNotificationAttachment(identifier: "", url: copy)
  }

  /// The buttons are declared apart, once for all the notifications that have the same.
  private func category(_ actions: [String: String]) async -> String {
    let names = actions.keys.sorted()
    let id = names.map { "\($0)=\(actions[$0]!)" }.joined(separator: "&")
    let buttons = names.map { UNNotificationAction(identifier: $0, title: actions[$0]!, options: .foreground) }
    var known = await center.notificationCategories()
    known.insert(UNNotificationCategory(identifier: id, actions: buttons, intentIdentifiers: []))
    center.setNotificationCategories(known)
    return id
  }

  // Not the `async` versions of these: they answer outside of the main thread, which crashes

  /// While the app is open too, like Android.
  nonisolated func userNotificationCenter(
    _: UNUserNotificationCenter, willPresent notification: UNNotification,
    withCompletionHandler answer: @escaping (UNNotificationPresentationOptions) -> Void
  ) {
    let important = notification.request.content.userInfo["important"] as? Bool ?? false
    answer(important ? [.banner, .list, .sound] : [.banner, .list])
  }

  nonisolated func userNotificationCenter(
    _: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
    withCompletionHandler done: @escaping () -> Void
  ) {
    let request = response.notification.request
    let action = response.actionIdentifier
    let known = action != UNNotificationDefaultActionIdentifier && action != UNNotificationDismissActionIdentifier
    let json = Data((request.content.userInfo["data"] as? String ?? "null").utf8)
    let event: [String: Any?] = [
      "id": Int(request.identifier),
      "action": known ? action : nil,
      "data": try? JSONSerialization.jsonObject(with: json, options: .fragmentsAllowed),
    ]
    MainActor.assumeIsolated {
      if let opened { opened.send(event) } else { waiting.append(event) }
    }
    done()
  }
}
