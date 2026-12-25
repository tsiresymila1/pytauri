package pytauri.device

import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.WindowManager
import androidx.core.content.FileProvider
import java.io.File
import java.util.Locale
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.PluginException

/** `pytauri_wheel.device`: what needs no permission of the user. */
class DevicePlugin : Plugin() {
  private inline fun <reified T> service(): T = context.getSystemService(T::class.java)

  @Command
  fun info() = mapOf(
    "model" to "${Build.MANUFACTURER} ${Build.MODEL}",
    "system" to "Android",
    "version" to Build.VERSION.RELEASE,
    "language" to Locale.getDefault().toLanguageTag(),
  )

  @Command
  fun battery(): Map<String, Any> {
    val battery = service<BatteryManager>()
    return mapOf(
      "level" to battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) / 100.0,
      "charging" to battery.isCharging,
    )
  }

  /** "wifi", "cellular", "other", or null without internet. */
  @Command
  fun network(): String? {
    val manager = service<ConnectivityManager>()
    val network = manager.getNetworkCapabilities(manager.activeNetwork) ?: return null
    return when {
      !network.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) -> null
      network.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
      network.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "cellular"
      else -> "other"
    }
  }

  @Command
  fun vibrate(call: Call) {
    val vibrator = service<Vibrator>()
    val length = call.long("milliseconds")
    if (Build.VERSION.SDK_INT >= 26) {
      vibrator.vibrate(VibrationEffect.createOneShot(length, VibrationEffect.DEFAULT_AMPLITUDE))
    } else {
      @Suppress("DEPRECATION") vibrator.vibrate(length)
    }
  }

  @Command
  fun torch(call: Call) {
    val cameras = context.getSystemService(Context.CAMERA_SERVICE) as CameraManager
    val id = cameras.cameraIdList.firstOrNull {
      cameras.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
    } ?: throw PluginException("this device has no flashlight")
    cameras.setTorchMode(id, call.boolean("on"))
  }

  @Command
  fun keepAwake(call: Call) = onMain {
    val flag = WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
    if (call.boolean("on")) activity.window.addFlags(flag) else activity.window.clearFlags(flag)
  }

  /** Android's share sheet, for a text or a file. */
  @Command
  fun share(call: Call) {
    val intent = Intent(Intent.ACTION_SEND).setType(call.string("mime"))
    if (!call.args.isNull("text")) intent.putExtra(Intent.EXTRA_TEXT, call.string("text"))
    if (!call.args.isNull("path")) {
      // the other app only sees what is shared: a copy in a directory for this
      val copy = File(context.cacheDir, "shared").apply { mkdirs() }
        .resolve(File(call.string("path")).name)
      File(call.string("path")).copyTo(copy, overwrite = true)
      val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", copy)
      intent.putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
      intent.clipData = ClipData.newRawUri(null, uri)
    }
    onMain { activity.startActivity(Intent.createChooser(intent, null)) }
  }
}
