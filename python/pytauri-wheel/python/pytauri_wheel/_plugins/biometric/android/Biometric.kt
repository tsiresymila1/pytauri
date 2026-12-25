package pytauri.biometric

import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_WEAK
import androidx.biometric.BiometricManager.Authenticators.DEVICE_CREDENTIAL
import androidx.biometric.BiometricPrompt
import androidx.fragment.app.FragmentActivity
import pytauri.Call
import pytauri.Command
import pytauri.Plugin

private const val ALLOWED = BIOMETRIC_WEAK or DEVICE_CREDENTIAL

/** `pytauri_wheel.biometric` */
class BiometricPlugin : Plugin() {
  @Command
  fun available() =
    BiometricManager.from(context).canAuthenticate(ALLOWED) == BiometricManager.BIOMETRIC_SUCCESS

  @Command
  fun authenticate(call: Call): Boolean = waitFor { result ->
    onMain {
      val info = BiometricPrompt.PromptInfo.Builder()
        .setTitle(call.string("reason"))
        .setAllowedAuthenticators(ALLOWED) // the code of the phone, if there is no fingerprint
        .build()
      val callback = object : BiometricPrompt.AuthenticationCallback() {
        override fun onAuthenticationSucceeded(r: BiometricPrompt.AuthenticationResult) {
          result.complete(true)
        }

        override fun onAuthenticationError(code: Int, message: CharSequence) {
          result.complete(false)
        }
      }
      BiometricPrompt(activity as FragmentActivity, callback).authenticate(info)
    }
  }
}
