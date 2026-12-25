import CoreLocation
import UIKit

/// `pytauri_wheel.location`
final class LocationPlugin: Plugin, CLLocationManagerDelegate {
  private let manager = CLLocationManager()
  private var waiting: [CheckedContinuation<Void, Never>] = []

  private var allowed: Bool {
    [.authorizedWhenInUse, .authorizedAlways].contains(manager.authorizationStatus)
  }

  override func setup() {
    manager.delegate = self

    // the user may only give an approximate location
    command("permission") { [unowned self] _ in
      if manager.authorizationStatus == .notDetermined {
        await withCheckedContinuation { answer in
          waiting.append(answer)
          manager.requestWhenInUseAuthorization()
        }
      }
      return allowed
    }

    command("watch") { [unowned self] call in
      if !allowed { throw PluginError("location is not allowed") }
      let watch = LocationWatch(
        call, interval: try call.double("interval") / 1000, distance: try call.double("distance"))
      call.onClose { watch.stop() }
      return nil
    }
  }

  nonisolated func locationManagerDidChangeAuthorization(_: CLLocationManager) {
    MainActor.assumeIsolated {
      if manager.authorizationStatus == .notDetermined { return }
      let answers = waiting
      waiting = []
      answers.forEach { $0.resume() }
    }
  }
}

private final class LocationWatch: NSObject, CLLocationManagerDelegate {
  private let manager = CLLocationManager()
  private let call: Call
  private let interval: Double
  private var last = Date.distantPast

  init(_ call: Call, interval: Double, distance: Double) {
    self.call = call
    self.interval = interval
    super.init()
    manager.delegate = self
    manager.distanceFilter = distance > 0 ? distance : kCLDistanceFilterNone
    manager.desiredAccuracy = kCLLocationAccuracyBest
    // `[plugins.background] service_type = "location"`
    let modes = Bundle.main.object(forInfoDictionaryKey: "UIBackgroundModes") as? [String]
    if modes?.contains("location") == true {
      manager.allowsBackgroundLocationUpdates = true
      manager.pausesLocationUpdatesAutomatically = false
    }
    if let known = manager.location { send(known) }  // at once, maybe old
    manager.startUpdatingLocation()
  }

  func stop() { manager.stopUpdatingLocation() }

  private func send(_ location: CLLocation) {
    call.send(
      [
        "latitude": location.coordinate.latitude,
        "longitude": location.coordinate.longitude,
        "accuracy": location.horizontalAccuracy,
        "altitude": location.verticalAccuracy > 0 ? location.altitude : nil,
        "speed": location.speed >= 0 ? location.speed : nil,
        "time": location.timestamp.timeIntervalSince1970,
      ] as [String: Any?])
  }

  func locationManager(_: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
    for location in locations where location.horizontalAccuracy >= 0 {
      // not exactly on time: a little early is on time
      if location.timestamp.timeIntervalSince(last) < interval * 0.9 { continue }
      last = location.timestamp
      send(location)
    }
  }

  // for now: no signal, for example
  func locationManager(_: CLLocationManager, didFailWithError _: any Error) {}
}
