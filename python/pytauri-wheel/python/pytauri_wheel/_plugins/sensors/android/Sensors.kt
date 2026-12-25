package pytauri.sensors

import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import java.util.concurrent.CopyOnWriteArrayList
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.PluginException

private val KINDS = mapOf(
  "accelerometer" to Sensor.TYPE_ACCELEROMETER,
  "gravity" to Sensor.TYPE_GRAVITY,
  "gyroscope" to Sensor.TYPE_GYROSCOPE,
  "magnetometer" to Sensor.TYPE_MAGNETIC_FIELD,
  "light" to Sensor.TYPE_LIGHT,
  "pressure" to Sensor.TYPE_PRESSURE,
  "proximity" to Sensor.TYPE_PROXIMITY,
)

/** `pytauri_wheel.sensors` */
class SensorsPlugin : Plugin() {
  private val manager get() = context.getSystemService(SensorManager::class.java)

  private inner class Listener(val call: Call, val sensor: Sensor, val period: Int) : SensorEventListener {
    fun start() = manager.registerListener(this, sensor, period)

    fun stop() = manager.unregisterListener(this)

    override fun onSensorChanged(event: SensorEvent) = call.send(event.values.take(3))

    override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) {}
  }

  private val listeners = CopyOnWriteArrayList<Listener>()

  private fun sensor(kind: String) =
    manager.getDefaultSensor(KINDS[kind] ?: throw PluginException("unknown sensor `$kind`"))

  @Command
  fun available() = KINDS.keys.filter { sensor(it) != null }

  @Command
  fun watch(call: Call) {
    val kind = call.string("kind")
    val sensor = sensor(kind) ?: throw PluginException("this device has no $kind")
    // faster than 200 a second needs a permission
    val period = (1_000_000 / call.double("rate")).toInt().coerceAtLeast(5_000)
    val listener = Listener(call, sensor, period).also { it.start() }
    listeners += listener
    call.onClose {
      listener.stop()
      listeners -= listener
    }
  }

  // nothing while the app is hidden: it would use the battery
  override fun onPause() = listeners.forEach { it.stop() }

  override fun onResume() = listeners.forEach { it.start() }
}
