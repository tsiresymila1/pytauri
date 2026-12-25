package pytauri

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat

private const val RED = 0xFF8E1B1B.toInt()

/**
 * An error of Python at the start, over the whole screen, in debug builds: there is no page
 * yet to show it in. The same look as the one of `pytauri-next dev` (`_red_screen.py`).
 *
 * `message`: the error, an empty line, then the lines of code that led to it.
 */
internal fun showRedScreen(activity: Activity, message: String) {
  fun dp(value: Int) = (value * activity.resources.displayMetrics.density).toInt()

  val (error, places) = message.split("\n\n", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
  val page = LinearLayout(activity).apply {
    orientation = LinearLayout.VERTICAL
    setPadding(dp(20), dp(24), dp(20), dp(24))
  }

  fun text(value: String, size: Float, color: Int = Color.WHITE, code: Boolean = false) {
    val view = TextView(activity)
    view.text = value
    view.textSize = size
    view.setTextColor(color)
    view.setTextIsSelectable(true)
    view.setLineSpacing(0f, 1.2f)
    if (code) view.typeface = Typeface.MONOSPACE
    page.addView(view, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = dp(16) })
  }

  text("The app cannot start", 16f)
  text(error, 20f, code = true)
  if (places.isNotEmpty()) text(places, 14f, Color.rgb(255, 224, 138), code = true)
  text("Fix it and save: the app starts again.", 16f)
  val copy = Button(activity).apply {
    this.text = "Copy"
    isAllCaps = false
    textSize = 16f
    setTextColor(RED)
    background = GradientDrawable().apply {
      setColor(Color.WHITE)
      cornerRadius = dp(8).toFloat()
    }
    setOnClickListener {
      activity.getSystemService(ClipboardManager::class.java)
        .setPrimaryClip(ClipData.newPlainText("error", message))
      this.text = "Copied"
    }
  }
  page.addView(copy, LinearLayout.LayoutParams(dp(120), dp(48)))

  val screen = ScrollView(activity).apply {
    setBackgroundColor(RED)
    isFillViewport = true
    addView(page)
  }
  activity.setContentView(screen)
  activity.window.decorView.setBackgroundColor(RED)
  WindowCompat.getInsetsController(activity.window, screen).apply {
    isAppearanceLightStatusBars = false
    isAppearanceLightNavigationBars = false
  }
  ViewCompat.setOnApplyWindowInsetsListener(screen) { view, insets ->
    val room = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
    view.setPadding(room.left, room.top, room.right, room.bottom)
    insets
  }
}
