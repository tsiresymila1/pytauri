package com.example.phone.camera

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.provider.MediaStore
import androidx.activity.result.ActivityResult
import androidx.core.content.FileProvider
import app.tauri.annotation.ActivityCallback
import app.tauri.annotation.Command
import app.tauri.annotation.InvokeArg
import app.tauri.annotation.Permission
import app.tauri.annotation.TauriPlugin
import app.tauri.plugin.Invoke
import app.tauri.plugin.Plugin
import java.io.File

@InvokeArg
class PictureArgs {
  lateinit var path: String // in the cache of the app: see res/xml/file_paths.xml
}

/** `requestPermissions`, which every plugin has, asks for the permissions declared here. */
@TauriPlugin(permissions = [Permission(strings = [Manifest.permission.CAMERA], alias = "camera")])
class CameraPlugin(private val activity: Activity) : Plugin(activity) {
  /** Open the camera app; the picture is written to `path`. */
  @Command
  fun takePicture(invoke: Invoke) {
    val file = File(invoke.parseArgs(PictureArgs::class.java).path)
    val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.fileprovider", file)
    val intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
      .putExtra(MediaStore.EXTRA_OUTPUT, uri)
      .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
    startActivityForResult(invoke, intent, "pictureTaken")
  }

  @ActivityCallback
  fun pictureTaken(invoke: Invoke, result: ActivityResult) {
    if (result.resultCode == Activity.RESULT_OK) invoke.resolve()
    else invoke.reject("no picture taken")
  }
}
