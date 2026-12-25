package pytauri.notification

import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.graphics.BitmapFactory
import android.os.Build
import androidx.core.app.NotificationCompat
import org.json.JSONObject
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.notificationIcon

private const val OPENED = "pytauri.notification"

private fun show(context: Context, spec: JSONObject) {
  val manager = context.getSystemService(NotificationManager::class.java)
  val channel = spec.getString("channel")
  val high = spec.getBoolean("important")
  if (Build.VERSION.SDK_INT >= 26) {
    val level = if (high) NotificationManager.IMPORTANCE_HIGH else NotificationManager.IMPORTANCE_DEFAULT
    manager.createNotificationChannel(NotificationChannel(channel, channel, level))
  }
  val id = spec.getInt("id")

  /** Opens the app, which gets `{id, action, data}`. */
  fun opening(action: String?, request: Int): PendingIntent {
    val opened = JSONObject().put("id", id).put("action", action).put("data", spec.opt("data"))
    val intent = context.packageManager.getLaunchIntentForPackage(context.packageName)!!
      .setPackage(null) // else Android starts a new activity, not the one that is open
      .putExtra(OPENED, opened.toString())
    val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    return PendingIntent.getActivity(context, id * 10 + request, intent, flags)
  }

  val builder = NotificationCompat.Builder(context, channel)
    .setSmallIcon(notificationIcon(context))
    .setContentTitle(spec.getString("title"))
    .setContentText(spec.getString("body"))
    .setStyle(NotificationCompat.BigTextStyle().bigText(spec.getString("body")))
    .setPriority(if (high) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_DEFAULT)
    .setContentIntent(opening(null, 0))
    .setAutoCancel(true)
    .setOngoing(spec.getBoolean("ongoing"))
    .setOnlyAlertOnce(true)
  if (!spec.isNull("progress")) builder.setProgress(1000, (spec.getDouble("progress") * 1000).toInt(), false)
  if (!spec.isNull("image")) {
    val image = BitmapFactory.decodeFile(spec.getString("image"))
    if (image != null) {
      builder.setLargeIcon(image).setStyle(NotificationCompat.BigPictureStyle().bigPicture(image))
    }
  }
  val actions = spec.getJSONObject("actions")
  actions.keys().asSequence().take(3).forEachIndexed { i, action ->
    builder.addAction(0, actions.getString(action), opening(action, i + 1))
  }
  manager.notify(id, builder.build())
}

/** Shows a notification planned for later. */
class LaterReceiver : BroadcastReceiver() {
  override fun onReceive(context: Context, intent: Intent) =
    show(context, JSONObject(intent.getStringExtra("spec")!!))
}

/** `pytauri_wheel.notifications` */
class NotificationPlugin : Plugin() {
  private var opened: Call? = null

  private fun later(id: Int, spec: String): PendingIntent = PendingIntent.getBroadcast(
    context, id, Intent(context, LaterReceiver::class.java).putExtra("spec", spec),
    PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
  )

  /** Whether it is shown: false if the user does not want notifications. */
  @Command
  fun show(call: Call): Boolean {
    if (!context.getSystemService(NotificationManager::class.java).areNotificationsEnabled()) return false
    val at = call.long("at", 0)
    if (at == 0L) {
      show(context, call.args)
    } else {
      // to the nearest minutes: exact alarms need a special permission of the user
      context.getSystemService(AlarmManager::class.java)
        .setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, later(call.int("id"), call.args.toString()))
    }
    return true
  }

  @Command
  fun cancel(call: Call) {
    val id = call.int("id")
    context.getSystemService(NotificationManager::class.java).cancel(id)
    context.getSystemService(AlarmManager::class.java).cancel(later(id, ""))
  }

  /** The notifications tapped, also the one that started the app. */
  @Command
  fun opened(call: Call) {
    opened = call
    call.onClose { opened = null }
    onMain { onNewIntent(activity.intent) }
  }

  override fun onNewIntent(intent: Intent) {
    val call = opened ?: return
    val json = intent.getStringExtra(OPENED) ?: return
    intent.removeExtra(OPENED)
    call.send(JSONObject(json))
  }
}
