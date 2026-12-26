package pytauri.host

import android.os.Bundle
import android.view.WindowManager
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import pytauri.HostActivity

/** The whole screen, which stays on. A swipe from an edge shows the bars for a moment. */
class MainActivity : HostActivity() {
  override val backgroundColor: String? = {{color}}
  override val edgeToEdge = true

  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    WindowCompat.getInsetsController(window, window.decorView).systemBarsBehavior =
      WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
  }

  // Android shows the bars again with a dialog, or when the user comes back
  override fun onWindowFocusChanged(hasFocus: Boolean) {
    super.onWindowFocusChanged(hasFocus)
    val bars = WindowCompat.getInsetsController(window, window.decorView)
    // not after `screen.set_fullscreen(False)`
    if (hasFocus && bars.systemBarsBehavior == WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE) {
      bars.hide(WindowInsetsCompat.Type.systemBars())
    }
  }
}
