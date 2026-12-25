package pytauri

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.activity.result.ActivityResult
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ExecutionException
import org.json.JSONArray
import org.json.JSONObject

/**
 * A method that Python can call: `await AndroidPlugin("my-plugin").call("method", {...})`.
 *
 * It takes nothing, or a [Call]. What it returns is the answer: `null`, a boolean, a number,
 * a string, a `Map` or a `List` of these. An exception becomes an `AndroidPluginError`.
 *
 * It runs outside of the main thread: it can be slow. What must be on the main thread (views,
 * dialogs) goes in [Plugin.onMain].
 */
@Target(AnnotationTarget.FUNCTION)
@Retention(AnnotationRetention.RUNTIME)
annotation class Command

/** An error for Python, without a stack trace in the logs. */
class PluginException(message: String) : Exception(message)

/** The arguments of a command, and its events. */
class Call internal constructor(val args: JSONObject, private val id: Long) {
  private val cleanups = mutableListOf<() -> Unit>()
  private var closed = false

  private fun <T> get(name: String, default: T?, read: () -> T): T = when {
    !args.isNull(name) -> read()
    default != null -> default
    else -> throw PluginException("missing argument `$name`")
  }

  fun string(name: String, default: String? = null) = get(name, default) { args.getString(name) }

  fun int(name: String, default: Int? = null) = get(name, default) { args.getInt(name) }

  fun long(name: String, default: Long? = null) = get(name, default) { args.getLong(name) }

  fun double(name: String, default: Double? = null) = get(name, default) { args.getDouble(name) }

  fun boolean(name: String, default: Boolean? = null) =
    get(name, default) { args.getBoolean(name) }

  fun strings(name: String): List<String> =
    args.optJSONArray(name)?.let { a -> List(a.length()) { a.getString(it) } } ?: emptyList()

  /** Send an event to Python: `on_event`, or `async for` over `stream()`. From any thread. */
  fun send(event: Any?) {
    if (id != 0L && !closed) Native.event(id, encode(event))
  }

  /** What to do when Python no longer listens to the events: stop a sensor... */
  fun onClose(cleanup: () -> Unit) {
    val now = synchronized(this) { closed.also { if (!it) cleanups += cleanup } }
    if (now) cleanup()
  }

  internal fun close() {
    val todo = synchronized(this) {
      closed = true
      cleanups.toList().also { cleanups.clear() }
    }
    todo.forEach { it() }
  }
}

/**
 * The base of the plugins: a class without constructor arguments, named in `plugin.toml`.
 *
 * Created at the first call from Python. It may be in the process of the background tasks,
 * where there is no activity.
 */
abstract class Plugin {
  /** The application. */
  lateinit var context: Context
    internal set

  /** The activity of the app; an error while there is none (in the background). */
  val activity: Activity
    get() = Bridge.activity ?: throw PluginException("the app is not open")

  /** The activity is shown again: listen to the sensors, the camera... */
  open fun onResume() {}

  /** The activity is hidden. */
  open fun onPause() {}

  /** The app was opened by this intent, while it was already running. */
  open fun onNewIntent(intent: Intent) {}

  /** Run `block` on the main thread, and return its result. */
  fun <T> onMain(block: () -> T): T {
    if (Looper.myLooper() == Looper.getMainLooper()) return block()
    return waitFor { result ->
      Handler(Looper.getMainLooper()).post {
        try {
          result.complete(block())
        } catch (e: Throwable) {
          result.completeExceptionally(e)
        }
      }
    }
  }

  /** Wait for an answer that Android gives in a callback: it calls `result.complete(...)`. */
  fun <T> waitFor(start: (result: CompletableFuture<T>) -> Unit): T {
    check(Looper.myLooper() != Looper.getMainLooper()) { "waitFor() blocks the main thread" }
    val result = CompletableFuture<T>()
    Bridge.pending += result
    try {
      start(result)
      return result.get()
    } catch (e: ExecutionException) {
      throw e.cause ?: e
    } finally {
      Bridge.pending -= result
    }
  }

  /** Open another activity (the camera, a file picker) and wait for its result. */
  fun startForResult(intent: Intent): ActivityResult {
    val host = activity as HostActivity
    return waitFor { result -> onMain { host.launch(intent, result) } }
  }

  fun hasPermission(name: String) =
    // Android 13 made it one: before, notifications are allowed
    (name == "android.permission.POST_NOTIFICATIONS" && Build.VERSION.SDK_INT < 33) || context.checkSelfPermission(name) == PackageManager.PERMISSION_GRANTED

  /**
   * Ask the user for permissions, that `plugin.toml` lists too; whether all are granted.
   * Android shows its dialog the first times only.
   */
  fun requestPermissions(vararg names: String): Boolean {
    if (names.all(::hasPermission)) return true
    val host = activity as HostActivity
    return waitFor { result -> onMain { host.askPermissions(names, result) } }
  }

  @Command
  fun requestPermission(call: Call) = requestPermissions(*call.strings("names").toTypedArray())
}

/** JSON of a value given by a plugin. */
internal fun encode(value: Any?): String = when (val json = toJson(value)) {
  is String -> JSONObject.quote(json)
  else -> json.toString()
}

private fun toJson(value: Any?): Any = when (value) {
  null, Unit -> JSONObject.NULL
  is JSONObject, is JSONArray, is Boolean, is String, is Int, is Long -> value
  is Float -> toJson(value.toDouble())
  is Double -> if (value.isFinite()) value else JSONObject.NULL
  is Number -> value.toDouble()
  is Map<*, *> -> JSONObject().also { o -> value.forEach { (k, v) -> o.put(k.toString(), toJson(v)) } }
  is Iterable<*> -> JSONArray().also { a -> value.forEach { a.put(toJson(it)) } }
  is Array<*> -> toJson(value.asList())
  is FloatArray -> toJson(value.asList())
  is IntArray -> toJson(value.asList())
  else -> value.toString()
}
