package com.example.phone.sensors

import android.app.Activity
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.BatteryManager
import android.os.Build
import app.tauri.annotation.Command
import app.tauri.annotation.InvokeArg
import app.tauri.annotation.TauriPlugin
import app.tauri.plugin.Channel
import app.tauri.plugin.Invoke
import app.tauri.plugin.JSObject
import app.tauri.plugin.Plugin

@InvokeArg
class GyroscopeArgs {
  lateinit var channel: Channel // `on_event` of Python
}

@TauriPlugin
class SensorsPlugin(private val activity: Activity) : Plugin(activity), SensorEventListener {
  private val manager = activity.getSystemService(Context.SENSOR_SERVICE) as SensorManager
  private val gyroscope = manager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
  private var channel: Channel? = null

  @Command
  fun info(invoke: Invoke) {
    val battery = activity.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
    invoke.resolve(
      JSObject()
        .put("model", "${Build.MANUFACTURER} ${Build.MODEL}")
        .put("battery", battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY))
    )
  }

  @Command
  fun startGyroscope(invoke: Invoke) {
    if (gyroscope == null) return invoke.reject("this phone has no gyroscope")
    channel = invoke.parseArgs(GyroscopeArgs::class.java).channel
    listen()
    invoke.resolve()
  }

  @Command
  fun stopGyroscope(invoke: Invoke) {
    channel = null
    manager.unregisterListener(this)
    invoke.resolve()
  }

  private fun listen() {
    if (channel != null) manager.registerListener(this, gyroscope, SensorManager.SENSOR_DELAY_GAME)
  }

  // no sensor while the app is not shown: it would use the battery
  override fun onPause() = manager.unregisterListener(this)

  override fun onResume() = listen()

  override fun onSensorChanged(event: SensorEvent) {
    val (x, y, z) = event.values
    channel?.send(JSObject().put("x", x).put("y", y).put("z", z))
  }

  override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) {}
}
