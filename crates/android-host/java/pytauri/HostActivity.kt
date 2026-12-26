package pytauri

import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import android.view.View
import android.view.WindowManager
import android.webkit.WebView
import androidx.activity.OnBackPressedCallback
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.ActivityResult
import androidx.activity.result.contract.ActivityResultContract
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.graphics.ColorUtils
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import java.util.concurrent.CompletableFuture
import java.util.concurrent.atomic.AtomicInteger
import pytauri.host.TauriActivity

/** Whether Python was started in this process: it cannot be a second time. */
private var started = false

/** The parent of the activity of the app (`MainActivity`, which can override everything). */
abstract class HostActivity : TauriActivity() {
  /** Behind the page, and under the bars of Android. `null`: white or black, like the system. */
  protected open val backgroundColor: String? = null

  /** The page also goes under the bars, and leaves room itself (`env(safe-area-inset-top)`). */
  protected open val edgeToEdge = false

  /** Set by `setBars`, instead of `backgroundColor`. */
  private var barsColor: String? = null

  private val requests = AtomicInteger()
  private var webView: WebView? = null

  override fun onCreate(savedInstanceState: Bundle?) {
    // Android may destroy an activity and create it again in the same process, after some
    // changes of the settings. Tauri would run the app a second time: start a new process
    if (started) {
      startActivity(
        Intent(intent) // with its data: a link, the button of a notification
          .setClass(this, javaClass)
          .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
      )
      Runtime.getRuntime().exit(0)
    }
    started = true
    Bridge.attach(this)
    Bridge.activity = this
    enableEdgeToEdge()
    super.onCreate(savedInstanceState)
    showBars()
    // the first WebView of a process loads its engine and starts its renderer: while Python
    // imports the app, once the window is drawn, not after
    window.decorView.post { WebView(applicationContext).destroy() }
    // back: the previous page, then the home screen. The app stays ready, as it was left
    onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
      override fun handleOnBackPressed() {
        val view = webView
        if (view != null && view.canGoBack()) view.goBack() else moveTaskToBack(true)
      }
    })
  }

  override fun onWebViewCreate(webView: WebView) {
    super.onWebViewCreate(webView)
    this.webView = webView
  }

  /** Dark mode on or off while the app is open: the page follows by itself, not the bars. */
  override fun onConfigurationChanged(newConfig: Configuration) {
    super.onConfigurationChanged(newConfig)
    showBars()
  }

  /** Paint the bars, `#rrggbb`; null: `backgroundColor` again. On the main thread. */
  fun setBars(color: String?) {
    barsColor = color
    showBars()
  }

  /** The whole screen for the page, which stays on. On the main thread. */
  fun setFullscreen(on: Boolean) {
    val keepOn = WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
    if (on) window.addFlags(keepOn) else window.clearFlags(keepOn)
    val bars = WindowCompat.getInsetsController(window, window.decorView)
    bars.systemBarsBehavior =
      if (on) WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
      else WindowInsetsControllerCompat.BEHAVIOR_DEFAULT
    if (on) bars.hide(WindowInsetsCompat.Type.systemBars())
    else bars.show(WindowInsetsCompat.Type.systemBars())
    ViewCompat.requestApplyInsets(findViewById(android.R.id.content))
  }

  private val isFullscreen
    get() = WindowCompat.getInsetsController(window, window.decorView).systemBarsBehavior ==
      WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE

  /** Android shows the bars again with a dialog, or when the user comes back. */
  override fun onWindowFocusChanged(hasFocus: Boolean) {
    super.onWindowFocusChanged(hasFocus)
    if (hasFocus && isFullscreen) {
      WindowCompat.getInsetsController(window, window.decorView)
        .hide(WindowInsetsCompat.Type.systemBars())
    }
  }

  override fun onResume() {
    super.onResume()
    Bridge.onResume()
  }

  override fun onPause() {
    super.onPause()
    Bridge.onPause()
  }

  override fun onNewIntent(intent: Intent) {
    super.onNewIntent(intent)
    setIntent(intent)
    Bridge.onNewIntent(intent)
  }

  override fun onDestroy() {
    super.onDestroy()
    Bridge.onDestroy(this)
  }

  internal fun launch(intent: Intent, result: CompletableFuture<ActivityResult>) =
    request(ActivityResultContracts.StartActivityForResult(), intent, result) { it }

  internal fun askPermissions(names: Array<out String>, result: CompletableFuture<Boolean>) =
    request(ActivityResultContracts.RequestMultiplePermissions(), arrayOf(*names), result) {
      it.values.all { granted -> granted }
    }

  private fun <I, O, T> request(
    contract: ActivityResultContract<I, O>,
    input: I,
    result: CompletableFuture<T>,
    map: (O) -> T,
  ) {
    val key = "pytauri-${requests.incrementAndGet()}"
    val launcher = activityResultRegistry.register(key, contract) { result.complete(map(it)) }
    result.whenComplete { _, _ -> runOnUiThread { launcher.unregister() } }
    launcher.launch(input)
  }

  private fun showBars() {
    val night = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK
    val system = if (night == Configuration.UI_MODE_NIGHT_YES) Color.BLACK else Color.WHITE
    val color = (barsColor ?: backgroundColor)?.let(Color::parseColor) ?: system
    window.decorView.setBackgroundColor(color)
    val bars = WindowCompat.getInsetsController(window, window.decorView)
    bars.isAppearanceLightStatusBars = ColorUtils.calculateLuminance(color) > 0.5
    bars.isAppearanceLightNavigationBars = bars.isAppearanceLightStatusBars
    val content = findViewById<View>(android.R.id.content)
    ViewCompat.setOnApplyWindowInsetsListener(content) { view, insets ->
      if (edgeToEdge || isFullscreen) { // the page leaves room itself
        view.setPadding(0, 0, 0, 0)
        return@setOnApplyWindowInsetsListener insets
      }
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
