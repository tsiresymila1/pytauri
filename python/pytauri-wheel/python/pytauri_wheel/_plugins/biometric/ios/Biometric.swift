import LocalAuthentication

/// `pytauri_wheel.biometric`: Face ID, Touch ID, or the code of the phone.
final class BiometricPlugin: Plugin {
  override func setup() {
    command("available") { _ in LAContext().canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) }

    command("authenticate") { call in
      let reason = try call.string("reason")
      return (try? await LAContext().evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason)) ?? false
    }
  }
}
