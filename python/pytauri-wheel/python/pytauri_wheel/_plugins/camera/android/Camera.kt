package pytauri.camera

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Intent
import android.content.pm.PackageManager
import android.provider.MediaStore
import androidx.core.content.FileProvider
import java.io.File
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.PluginException

/** `pytauri_wheel.camera`: the camera app of the phone, so no permission is needed. */
class CameraPlugin : Plugin() {
  /** Whether a picture (or a video) was written to `path`; false if the user gave up. */
  @Command
  fun capture(call: Call): Boolean {
    // not needed, unless another plugin declares it: then Android wants it granted
    val camera = "android.permission.CAMERA"
    val declared = context.packageManager
      .getPackageInfo(context.packageName, PackageManager.GET_PERMISSIONS).requestedPermissions
    if (declared?.contains(camera) == true && !requestPermissions(camera)) {
      throw PluginException("the camera is not allowed")
    }
    val file = File(call.string("path"))
    val shared = File(context.cacheDir, "shared").apply { mkdirs() }
      .resolve("${System.nanoTime()}.${file.extension}")
    val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", shared)
    val action =
      if (call.boolean("video")) MediaStore.ACTION_VIDEO_CAPTURE else MediaStore.ACTION_IMAGE_CAPTURE
    val intent = Intent(action)
      .putExtra(MediaStore.EXTRA_OUTPUT, uri)
      .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
    intent.clipData = ClipData.newRawUri(null, uri)
    try {
      if (startForResult(intent).resultCode != Activity.RESULT_OK) return false
      shared.copyTo(file, overwrite = true)
      return true
    } catch (e: ActivityNotFoundException) {
      throw PluginException("there is no camera app")
    } finally {
      shared.delete()
    }
  }
}
