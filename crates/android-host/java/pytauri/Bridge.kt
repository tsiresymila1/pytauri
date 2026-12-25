package pytauri

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.app.Application
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.util.Log
import java.lang.reflect.InvocationTargetException
import java.lang.reflect.Method
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CopyOnWriteArrayList
import org.json.JSONObject

/** The functions of `libpytauri_host.so` (`crates/android-host/src/native.rs`). */
internal object Native {
  /** Before anything else, in each process: give the native side the class it calls. */
  external fun attach(bridge: Class<*>)

  /** An event of the call `id`, for Python. */
  external fun event(id: Long, json: String)

  /** Run Python for the background tasks, without a window. Returns when they are over. */
  external fun background()
}

/** What Python calls: finds the plugin and its method. */
internal object Bridge {
  @Volatile
  var activity: HostActivity? = null

  /** Commands waiting for the activity: they fail if it goes away. */
  val pending = CopyOnWriteArrayList<CompletableFuture<*>>()

  private val plugins = ConcurrentHashMap<String, Plugin>()
  private val calls = ConcurrentHashMap<Long, Call>()
  private lateinit var context: Context

  /** In `onCreate` of the activity or of the service: whichever comes first in a process. */
  fun attach(context: Context) {
    this.context = context.applicationContext
    if (processName() != context.packageName) System.loadLibrary("pytauri_host")
    Native.attach(Bridge::class.java)
  }

  @SuppressLint("PrivateApi", "DiscouragedPrivateApi")
  fun processName(): String =
    if (android.os.Build.VERSION.SDK_INT >= 28) Application.getProcessName()
    else Class.forName("android.app.ActivityThread")
      .getDeclaredMethod("currentProcessName").invoke(null) as String

  fun plugin(className: String): Plugin = plugins.getOrPut(className) {
    val plugin = Class.forName(className).getDeclaredConstructor().newInstance() as? Plugin
      ?: throw PluginException("$className does not extend pytauri.Plugin")
    plugin.also { it.context = context }
  }

  private fun method(plugin: Plugin, name: String): Method =
    plugin.javaClass.methods.firstOrNull {
      it.name == name && it.isAnnotationPresent(Command::class.java)
    } ?: throw PluginException("no @Command named `$name` in ${plugin.javaClass.name}")

  /** Called by the native side, on a thread of Python. Returns `{"ok": ...}` or `{"error": ...}`. */
  @JvmStatic
  fun call(className: String, command: String, args: String, id: Long): String = try {
    val plugin = plugin(className)
    val method = method(plugin, command)
    val call = Call(JSONObject(args), id)
    if (id != 0L) calls[id] = call
    val answer = if (method.parameterTypes.isEmpty()) method.invoke(plugin)
    else method.invoke(plugin, call)
    "{\"ok\":${encode(answer)}}"
  } catch (e: Throwable) {
    val cause = (e as? InvocationTargetException)?.targetException ?: e
    if (id != 0L) close(id)
    if (cause !is PluginException) Log.w("pytauri", "$className.$command", cause)
    val message = if (cause is PluginException) cause.message else cause.toString()
    "{\"error\":${JSONObject.quote(message)}}"
  }

  /** Python no longer listens to the events of the call `id`. */
  @JvmStatic
  fun close(id: Long) {
    try {
      calls.remove(id)?.close()
    } catch (e: Throwable) {
      Log.w("pytauri", "stopping the events", e)
    }
  }

  /** Python is over because of an error: without this, the user looks at an empty window. */
  @JvmStatic
  fun fail(message: String) {
    val activity = activity ?: return
    val debug = activity.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE != 0
    activity.runOnUiThread {
      if (activity.isFinishing) return@runOnUiThread
      AlertDialog.Builder(activity)
        .setTitle(activity.applicationInfo.loadLabel(activity.packageManager))
        // the end of the traceback tells the error; in a release, it is only in the logs
        .setMessage(if (debug) message.takeLast(1500) else "The app stopped because of an error.")
        .setPositiveButton(android.R.string.ok) { _, _ -> activity.finishAndRemoveTask() }
        .setCancelable(false)
        .show()
    }
  }

  fun onResume() = plugins.values.forEach { it.onResume() }

  fun onPause() = plugins.values.forEach { it.onPause() }

  fun onNewIntent(intent: Intent) = plugins.values.forEach { it.onNewIntent(intent) }

  fun onDestroy(activity: Activity) {
    if (this.activity !== activity) return
    this.activity = null
    pending.forEach { it.completeExceptionally(PluginException("the app was closed")) }
  }
}

/** For `pytauri_wheel.background`: Python without a window, in a process of its own. */
object BackgroundPython {
  /** On the main thread, first. */
  fun attach(context: Context) = Bridge.attach(context)

  /** Run Python until its end. */
  fun run() = Native.background()
}

/**
 * The small icon of the notifications: `res/drawable/ic_notification` of the app, else a bell.
 * Android only draws its shape, in white: the icon of the app would be a disc.
 */
fun notificationIcon(context: Context): Int =
  context.resources.getIdentifier("ic_notification", "drawable", context.packageName)
    .takeIf { it != 0 } ?: android.R.drawable.ic_popup_reminder
