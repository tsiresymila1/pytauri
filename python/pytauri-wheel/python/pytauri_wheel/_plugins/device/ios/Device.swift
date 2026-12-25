import AVFoundation
import AudioToolbox
import Network
import UIKit

/// `pytauri_wheel.device`: what needs no permission of the user.
final class DevicePlugin: Plugin {
  private let network = NWPathMonitor()

  override func setup() {
    network.start(queue: .global())
    UIDevice.current.isBatteryMonitoringEnabled = true

    command("info") { _ in
      let device = UIDevice.current
      return [
        "model": "Apple \(Self.model())",
        "system": "iOS",
        "version": device.systemVersion,
        "language": Locale.preferredLanguages.first ?? "en-US",
      ]
    }

    command("battery") { _ in
      let device = UIDevice.current
      if device.batteryLevel < 0 { return nil }  // the simulator
      let charging = device.batteryState == .charging || device.batteryState == .full
      return ["level": Double(device.batteryLevel), "charging": charging]
    }

    // "wifi", "cellular", "other", or null without internet
    command("network") { [network] _ in
      let path = network.currentPath
      if path.status != .satisfied { return nil }
      if path.usesInterfaceType(.wifi) { return "wifi" }
      return path.usesInterfaceType(.cellular) ? "cellular" : "other"
    }

    // iOS does not let an app choose how long: a tap, or the usual vibration
    command("vibrate") { call in
      if try call.int("milliseconds") > 100 {
        AudioServicesPlaySystemSound(kSystemSoundID_Vibrate)
      } else {
        UIImpactFeedbackGenerator(style: .medium).impactOccurred()
      }
      return nil
    }

    command("torch") { call in
      let on = try call.bool("on")
      guard let camera = AVCaptureDevice.default(for: .video), camera.hasTorch else {
        throw PluginError("this device has no flashlight")
      }
      try camera.lockForConfiguration()
      defer { camera.unlockForConfiguration() }
      camera.torchMode = on ? .on : .off
      return nil
    }

    command("keepAwake") { call in
      UIApplication.shared.isIdleTimerDisabled = try call.bool("on")
      return nil
    }

    // the share sheet, for a text or a file
    command("share") { [unowned self] call in
      var items: [Any] = []
      if let text = call.args["text"] as? String { items.append(text) }
      if let path = call.args["path"] as? String { items.append(URL(fileURLWithPath: path)) }
      let parent = try viewController
      let sheet = UIActivityViewController(activityItems: items, applicationActivities: nil)
      // an iPad shows it next to something
      sheet.popoverPresentationController?.sourceView = parent.view
      sheet.popoverPresentationController?.sourceRect = CGRect(
        x: parent.view.bounds.midX, y: parent.view.bounds.midY, width: 0, height: 0)
      parent.present(sheet, animated: true)
      return nil
    }
  }

  /// Like `iPhone18,4`: iOS has no function for the commercial name.
  private static func model() -> String {
    if let simulated = ProcessInfo.processInfo.environment["SIMULATOR_MODEL_IDENTIFIER"] {
      return simulated
    }
    var system = utsname()
    uname(&system)
    return withUnsafeBytes(of: &system.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
  }
}
