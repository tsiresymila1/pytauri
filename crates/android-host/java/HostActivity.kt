package pytauri.host

import android.content.Intent
import android.os.Bundle

/** Whether Python was started in this process: it cannot be a second time. */
private var started = false

/**
 * The parent of the activity of the app.
 *
 * Android may destroy an activity and create it again in the same process: after some
 * changes of the settings, or when the app is opened again. Tauri would then run the app a
 * second time: start a new process instead.
 */
abstract class HostActivity : TauriActivity() {
  override fun onCreate(savedInstanceState: Bundle?) {
    if (started) {
      startActivity(
        Intent(this, javaClass)
          .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
      )
      Runtime.getRuntime().exit(0)
    }
    started = true
    super.onCreate(savedInstanceState)
  }
}
