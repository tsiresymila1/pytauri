package pytauri.go

import android.content.Intent
import android.os.Build
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.PluginException

class GoPlugin : Plugin() {
  @Command
  fun model() = Build.MODEL

  /** Whether the app can reach the computer: since Android 17, the user has to agree. */
  @Command
  fun allowNetwork() =
    Build.VERSION.SDK_INT < 37 || requestPermissions("android.permission.ACCESS_LOCAL_NETWORK")

  /** The text of the QR code that the user scans; null if they gave up. */
  @Command
  fun scan(): String? = waitFor { result ->
    onMain {
      val options = GmsBarcodeScannerOptions.Builder()
        .setBarcodeFormats(Barcode.FORMAT_QR_CODE)
        .enableAutoZoom()
        .build()
      GmsBarcodeScanning.getClient(activity, options).startScan()
        .addOnSuccessListener { result.complete(it.rawValue) }
        .addOnCanceledListener { result.complete(null) }
        .addOnFailureListener {
          result.completeExceptionally(PluginException("The scanner is not available: ${it.message}"))
        }
    }
  }

  /** The address the app was opened with (`pytauri-go://...`), once. */
  @Command
  fun link(): String? {
    val link = activity.intent?.dataString
    activity.intent?.data = null
    return link
  }

  /** Python starts only once in a process: start another one. */
  @Command
  fun restart() {
    val activity = activity
    activity.runOnUiThread {
      activity.startActivity(
        Intent(activity, activity.javaClass)
          .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
      )
      Runtime.getRuntime().exit(0)
    }
  }

  /** The error screen of `android dev`, without the end of Python. */
  @Command
  fun fail(call: Call) {
    // internal to the host of PyTauri: not visible from here in Kotlin
    Class.forName("pytauri.Bridge").getMethod("fail", String::class.java)
      .invoke(null, call.string("message"))
  }
}
