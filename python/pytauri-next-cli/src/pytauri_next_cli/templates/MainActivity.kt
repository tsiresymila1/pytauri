package pytauri.host

import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import android.view.View
import androidx.activity.enableEdgeToEdge
import androidx.core.graphics.ColorUtils
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat

private val BACKGROUND: String? = {{color}}
private const val EDGE_TO_EDGE = {{edge_to_edge}}

class MainActivity : TauriActivity() {
  override fun onCreate(savedInstanceState: Bundle?) {
    enableEdgeToEdge()
    super.onCreate(savedInstanceState)

    val night = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK
    val system = if (night == Configuration.UI_MODE_NIGHT_YES) Color.BLACK else Color.WHITE
    val color = BACKGROUND?.let(Color::parseColor) ?: system
    window.decorView.setBackgroundColor(color)
    val bars = WindowCompat.getInsetsController(window, window.decorView)
    bars.isAppearanceLightStatusBars = ColorUtils.calculateLuminance(color) > 0.5
    bars.isAppearanceLightNavigationBars = bars.isAppearanceLightStatusBars

    if (EDGE_TO_EDGE) return
    val content = findViewById<View>(android.R.id.content)
    ViewCompat.setOnApplyWindowInsetsListener(content) { view, insets ->
      val room = insets.getInsets(
        WindowInsetsCompat.Type.systemBars() or
          WindowInsetsCompat.Type.displayCutout() or
          WindowInsetsCompat.Type.ime()
      )
      view.setPadding(room.left, room.top, room.right, room.bottom)
      WindowInsetsCompat.CONSUMED // the page has nothing left to avoid
    }
  }
}
