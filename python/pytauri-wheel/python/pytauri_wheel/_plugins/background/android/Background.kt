package pytauri.background

import android.Manifest
import android.app.ActivityManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PersistableBundle
import android.os.Process
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import java.util.concurrent.LinkedBlockingQueue
import kotlin.concurrent.thread
import pytauri.BackgroundPython
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.PluginException
import pytauri.notificationIcon

private const val MESSAGE = "pytauri.background.MESSAGE"
private const val CHANNEL = "background"

/** The tasks of the background process, that Python takes one by one. */
internal object Tasks {
  private class Task(val done: (failed: Boolean) -> Unit)

  private val orders = LinkedBlockingQueue<Map<String, Any>>()
  private val running = mutableMapOf<String, Task>()
  private val main = Handler(Looper.getMainLooper())
  private var started = false

  /** Leave some time to the next task, then free the memory. A process has one Python. */
  private val exit = Runnable { if (synchronized(this) { running.isEmpty() }) Process.killProcess(Process.myPid()) }

  /** Run `name`; `done` is called on the main thread. False if it runs already. */
  fun start(context: Context, name: String, args: String, done: (Boolean) -> Unit): Boolean {
    synchronized(this) {
      if (name in running) return false
      running[name] = Task(done)
    }
    main.removeCallbacks(exit)
    orders.put(mapOf("key" to name, "name" to name, "args" to args, "stop" to false))
    if (!started) {
      started = true
      BackgroundPython.attach(context)
      thread(name = "python") {
        BackgroundPython.run()
        Process.killProcess(Process.myPid()) // Python failed to start: nothing would run
      }
    }
    return true
  }

  fun stop(name: String) = orders.put(mapOf("key" to name, "stop" to true))

  fun next(): Map<String, Any> = orders.take()

  fun done(name: String, failed: Boolean) {
    val task = synchronized(this) { running.remove(name) } ?: return
    main.post {
      task.done(failed)
      main.postDelayed(exit, 5_000)
    }
  }

  fun names(): Set<String> = synchronized(this) { running.keys.toSet() }
}

/** The services: one Android service for all, there as long as one of them runs. */
class PythonService : Service() {
  private class Shown(var title: String, var text: String, var progress: Double?)

  private val shown = linkedMapOf<String, Shown>()

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onCreate() {
    super.onCreate()
    current = this
    if (Build.VERSION.SDK_INT >= 26) {
      val label = applicationInfo.loadLabel(packageManager)
      getSystemService(NotificationManager::class.java)
        .createNotificationChannel(NotificationChannel(CHANNEL, label, NotificationManager.IMPORTANCE_LOW))
    }
  }

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    val name = intent?.getStringExtra("name")
    if (name == null) {
      if (shown.isEmpty()) stopSelf()
      return START_NOT_STICKY
    }
    if (intent.action == "stop") {
      if (name in shown) Tasks.stop(name) else if (shown.isEmpty()) stopSelf()
      return START_NOT_STICKY
    }
    shown.getOrPut(name) {
      Shown(intent.getStringExtra("title")!!, intent.getStringExtra("text")!!, null)
    }
    startForeground(1, notification()) // within a few seconds, or Android stops the app
    Tasks.start(this, name, intent.getStringExtra("args")!!) {
      shown.remove(name)
      if (shown.isEmpty()) stopSelf() else notify(1)
    }
    return START_REDELIVER_INTENT // started again if Android needed its memory
  }

  /** Android 15 gives some types of services 6 hours a day: end cleanly before it stops us. */
  override fun onTimeout(startId: Int, fgsType: Int) = shown.keys.toList().forEach(Tasks::stop)

  override fun onDestroy() {
    current = null
    super.onDestroy()
  }

  fun update(title: String?, text: String?, progress: Double?) {
    val last = shown.values.lastOrNull() ?: return
    if (title != null) last.title = title
    if (text != null) last.text = text
    last.progress = progress
    notify(1)
  }

  private fun notify(id: Int) =
    getSystemService(NotificationManager::class.java).notify(id, notification())

  private fun notification(): Notification {
    val task = shown.values.last()
    val open = packageManager.getLaunchIntentForPackage(packageName)
      ?.let { PendingIntent.getActivity(this, 0, it, PendingIntent.FLAG_IMMUTABLE) }
    return NotificationCompat.Builder(this, CHANNEL)
      .setSmallIcon(notificationIcon(this))
      .setContentTitle(task.title)
      .setContentText(task.text)
      .setContentIntent(open)
      .setOngoing(true)
      .setOnlyAlertOnce(true)
      .apply { task.progress?.let { setProgress(1000, (it * 1000).toInt(), false) } }
      .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
      .build()
  }

  companion object {
    var current: PythonService? = null
  }
}

/** The periodic tasks. */
class PythonJob : JobService() {
  override fun onStartJob(params: JobParameters): Boolean {
    val name = params.extras.getString("name")!!
    return Tasks.start(this, name, "{}") { failed -> jobFinished(params, failed) }
  }

  override fun onStopJob(params: JobParameters): Boolean {
    Tasks.stop(params.extras.getString("name")!!)
    return true // later
  }
}

/** `pytauri_wheel.background` */
class BackgroundPlugin : Plugin() {
  private val jobs get() = context.getSystemService(JobScheduler::class.java)

  private fun intent(call: Call) =
    Intent(context, PythonService::class.java).putExtra("name", call.string("name"))

  // --- in the app

  /** Android 14 stops an app whose service uses the location... without the permission. */
  private fun checkPermission() {
    if (Build.VERSION.SDK_INT < 29) return
    val service = ComponentName(context, PythonService::class.java)
    val types = context.packageManager.getServiceInfo(service, 0).foregroundServiceType
    for ((type, permission) in listOf(
      ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION to Manifest.permission.ACCESS_COARSE_LOCATION,
      ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA to Manifest.permission.CAMERA,
      ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE to Manifest.permission.RECORD_AUDIO,
    )) {
      if (types and type != 0 && !hasPermission(permission)) {
        throw PluginException("this `service_type` needs $permission: ask the user before")
      }
    }
  }

  @Command
  fun start(call: Call) {
    checkPermission()
    val intent = intent(call)
    for (key in listOf("title", "text", "args")) intent.putExtra(key, call.string(key))
    ContextCompat.startForegroundService(context, intent)
  }

  private fun serviceRuns(): Boolean {
    val manager = context.getSystemService(ActivityManager::class.java)
    @Suppress("DEPRECATION") // still right for our own services
    return manager.getRunningServices(100).any { it.service.className == PythonService::class.java.name }
  }

  @Command
  fun stop(call: Call) {
    if (serviceRuns()) context.startService(intent(call).setAction("stop"))
  }

  @Command
  fun running(call: Call): Boolean {
    if (!serviceRuns()) return false
    val file = context.filesDir.resolve("pytauri-services")
    return file.isFile && call.string("name") in file.readLines()
  }

  @Command
  fun schedule(call: Call) {
    val name = call.string("name")
    val interval = call.long("interval")
    val network = if (call.boolean("network")) JobInfo.NETWORK_TYPE_ANY else JobInfo.NETWORK_TYPE_NONE
    val job = JobInfo.Builder(name.hashCode(), ComponentName(context, PythonJob::class.java))
      .setPeriodic(interval)
      .setPersisted(true)
      .setRequiredNetworkType(network)
      .setRequiresCharging(call.boolean("charging"))
      .setExtras(PersistableBundle().apply { putString("name", name) })
      .build()
    val same = jobs.getPendingJob(job.id)?.let {
      it.intervalMillis == job.intervalMillis && it.isRequireCharging == job.isRequireCharging &&
        @Suppress("DEPRECATION") (it.networkType == job.networkType)
    } ?: false
    if (same) return // scheduling again would restart its clock
    if (jobs.schedule(job) != JobScheduler.RESULT_SUCCESS) throw PluginException("Android refused the task")
  }

  @Command
  fun unschedule(call: Call) = jobs.cancel(call.string("name").hashCode())

  @Command
  fun messages(call: Call) {
    val receiver = object : BroadcastReceiver() {
      override fun onReceive(context: Context, intent: Intent) = call.send(intent.getStringExtra("message"))
    }
    ContextCompat.registerReceiver(
      context, receiver, IntentFilter(MESSAGE), ContextCompat.RECEIVER_NOT_EXPORTED
    )
    call.onClose { context.unregisterReceiver(receiver) }
  }

  // --- in the background process

  @Command
  fun next(): Map<String, Any> = Tasks.next().also { save() }

  @Command
  fun done(call: Call) {
    Tasks.done(call.string("key"), call.boolean("failed"))
    save()
  }

  /** For `running`, which is asked from the other process. */
  private fun save() = context.filesDir.resolve("pytauri-services").writeText(Tasks.names().joinToString("\n"))

  @Command
  fun update(call: Call) {
    fun text(key: String) = if (call.args.isNull(key)) null else call.string(key)
    val progress = if (call.args.isNull("progress")) null else call.double("progress")
    onMain { PythonService.current?.update(text("title"), text("text"), progress) }
  }

  @Command
  fun send(call: Call) = context.sendBroadcast(
    Intent(MESSAGE).setPackage(context.packageName).putExtra("message", call.string("message"))
  )
}
