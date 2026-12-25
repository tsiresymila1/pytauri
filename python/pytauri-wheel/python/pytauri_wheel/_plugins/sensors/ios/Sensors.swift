import CoreMotion
import UIKit

private let gravity = 9.80665

/// `pytauri_wheel.sensors`, with the units and the directions of Android.
final class SensorsPlugin: Plugin {
  private let queue = OperationQueue()
  private let probe = CMMotionManager()

  private func available(_ kind: String) -> Bool {
    switch kind {
    case "accelerometer": return probe.isAccelerometerAvailable
    case "gravity": return probe.isDeviceMotionAvailable
    case "gyroscope": return probe.isGyroAvailable
    case "magnetometer": return probe.isMagnetometerAvailable
    case "pressure": return CMAltimeter.isRelativeAltitudeAvailable()
    case "proximity":
      let device = UIDevice.current
      if device.isProximityMonitoringEnabled { return true }
      // it says no if there is no sensor
      device.isProximityMonitoringEnabled = true
      defer { device.isProximityMonitoringEnabled = false }
      return device.isProximityMonitoringEnabled
    default: return false
    }
  }

  override func setup() {
    command("available") { [unowned self] _ in
      ["accelerometer", "gravity", "gyroscope", "magnetometer", "pressure", "proximity"].filter(available)
    }

    // iOS stops them while the app is hidden
    command("watch") { [unowned self] call in
      let kind = try call.string("kind")
      if !available(kind) { throw PluginError("this device has no \(kind)") }
      let period = 1 / min(max(try call.double("rate"), 0.1), 200)
      // one for each: they have one rate
      let motion = CMMotionManager()
      switch kind {
      case "accelerometer":
        motion.accelerometerUpdateInterval = period
        motion.startAccelerometerUpdates(to: queue) { data, _ in
          // iOS measures in g, and the other way round
          if let a = data?.acceleration { call.send([-a.x * gravity, -a.y * gravity, -a.z * gravity]) }
        }
      case "gravity":
        motion.deviceMotionUpdateInterval = period
        motion.startDeviceMotionUpdates(to: queue) { data, _ in
          if let g = data?.gravity { call.send([-g.x * gravity, -g.y * gravity, -g.z * gravity]) }
        }
      case "gyroscope":
        motion.gyroUpdateInterval = period
        motion.startGyroUpdates(to: queue) { data, _ in
          if let r = data?.rotationRate { call.send([r.x, r.y, r.z]) }
        }
      case "magnetometer":
        motion.magnetometerUpdateInterval = period
        motion.startMagnetometerUpdates(to: queue) { data, _ in
          if let m = data?.magneticField { call.send([m.x, m.y, m.z]) }
        }
      case "pressure":
        let altimeter = CMAltimeter()
        altimeter.startRelativeAltitudeUpdates(to: queue) { data, _ in
          if let data { call.send([data.pressure.doubleValue * 10]) }  // kPa
        }
        call.onClose { altimeter.stopRelativeAltitudeUpdates() }
      default:
        let device = UIDevice.current
        device.isProximityMonitoringEnabled = true
        let send = { call.send([device.proximityState ? 0.0 : 5.0]) }  // near, or not
        let observer = NotificationCenter.default.addObserver(
          forName: UIDevice.proximityStateDidChangeNotification, object: nil, queue: .main
        ) { _ in send() }
        send()
        call.onClose {
          NotificationCenter.default.removeObserver(observer)
          device.isProximityMonitoringEnabled = false
        }
      }
      call.onClose {
        motion.stopAccelerometerUpdates()
        motion.stopDeviceMotionUpdates()
        motion.stopGyroUpdates()
        motion.stopMagnetometerUpdates()
      }
      return nil
    }
  }
}
