import BackgroundTasks
import Network
import UIKit
import UserNotifications

/// `pytauri_wheel.background`. Everything runs in the app: iOS has no other process for it.
final class BackgroundPlugin: Plugin {
  private struct Task: Codable {
    var interval: Double
    var network: Bool
    var charging: Bool
    var next: Date
  }

  private static let key = "pytauri.background"
  private var running: [String: UIBackgroundTaskIdentifier] = [:]
  private var due: Call?
  /// The periodic tasks that Python runs now, and what iOS waits for.
  private var started: Set<String> = []
  private var orders: [BGTask] = []
  private var failed = false
  private let network = NWPathMonitor()

  private var tasks: [String: Task] {
    get {
      let data = UserDefaults.standard.data(forKey: Self.key)
      return data.flatMap { try? JSONDecoder().decode([String: Task].self, from: $0) } ?? [:]
    }
    set { UserDefaults.standard.set(try? JSONEncoder().encode(newValue), forKey: Self.key) }
  }

  private var id: String { Bundle.main.bundleIdentifier ?? "" }

  override func setup() {
    network.start(queue: .global())
    // iOS wants to know them before the app is launched
    for kind in ["refresh", "processing"] {
      BGTaskScheduler.shared.register(forTaskWithIdentifier: "\(id).\(kind)", using: .main) { task in
        MainActor.assumeIsolated { self.wake(task) }
      }
    }

    command("requestPermission") { _ in
      try await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge])
    }

    // a service: some seconds more when the user leaves the app
    command("begin") { [unowned self] call in
      let name = try call.string("name")
      if running[name] == nil {
        running[name] = UIApplication.shared.beginBackgroundTask(withName: name) { [weak self] in
          self?.end(name)
        }
      }
      return nil
    }

    command("end") { [unowned self] call in
      end(try call.string("name"))
      return nil
    }

    command("schedule") { [unowned self] call in
      let name = try call.string("name")
      let interval = try call.double("interval") / 1000
      let known = tasks[name]
      tasks[name] = Task(
        interval: interval, network: try call.bool("network"), charging: try call.bool("charging"),
        next: known.map { min($0.next, Date(timeIntervalSinceNow: interval)) } ?? Date())
      submit()
      runDue()
      return nil
    }

    command("unschedule") { [unowned self] call in
      tasks[try call.string("name")] = nil
      submit()
      return nil
    }

    // the names of the tasks to run
    command("due") { [unowned self] call in
      due = call
      call.onClose { [weak self] in self?.due = nil }
      runDue()
      return nil
    }

    command("done") { [unowned self] call in
      started.remove(try call.string("name"))
      if try call.bool("failed") { failed = true }
      finish()
      return nil
    }
  }

  // one that is late runs when the app opens
  override func onResume() { runDue() }

  override func onPause() { submit() }

  private func end(_ name: String) {
    if let task = running.removeValue(forKey: name) { UIApplication.shared.endBackgroundTask(task) }
  }

  private func runDue() {
    guard let due else { return }
    for (name, task) in tasks where task.next <= Date() && !started.contains(name) {
      if task.network && network.currentPath.status == .unsatisfied { continue }
      if task.charging && UIDevice.current.batteryState == .unplugged { continue }
      tasks[name]?.next = Date(timeIntervalSinceNow: task.interval)
      started.insert(name)
      due.send(name)
    }
  }

  /// iOS starts the app, without showing it, or wakes it up.
  private func wake(_ order: BGTask) {
    orders.append(order)
    order.expirationHandler = { [weak self] in
      DispatchQueue.main.async {
        guard let self, let index = self.orders.firstIndex(of: order) else { return }
        self.orders.remove(at: index)
        order.setTaskCompleted(success: false)
      }
    }
    submit()
    runDue()
    if due != nil { finish() }  // else Python starts
  }

  private func finish() {
    guard started.isEmpty else { return }
    orders.forEach { $0.setTaskCompleted(success: !failed) }
    orders = []
    failed = false
  }

  /// Ask iOS for the next time.
  private func submit() {
    let scheduler = BGTaskScheduler.shared
    scheduler.cancelAllTaskRequests()
    let light = tasks.values.filter { !$0.network && !$0.charging }.map(\.next).min()
    let heavy = tasks.values.filter { $0.network || $0.charging }
    if let light {
      let request = BGAppRefreshTaskRequest(identifier: "\(id).refresh")
      request.earliestBeginDate = light
      try? scheduler.submit(request)  // the simulator refuses all of them
    }
    if let next = heavy.map(\.next).min() {
      let request = BGProcessingTaskRequest(identifier: "\(id).processing")
      request.earliestBeginDate = next
      request.requiresNetworkConnectivity = heavy.allSatisfy(\.network)
      request.requiresExternalPower = heavy.allSatisfy(\.charging)
      try? scheduler.submit(request)
    }
  }
}
