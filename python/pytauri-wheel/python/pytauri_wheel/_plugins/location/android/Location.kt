package pytauri.location

import android.Manifest.permission.ACCESS_COARSE_LOCATION
import android.Manifest.permission.ACCESS_FINE_LOCATION
import android.annotation.SuppressLint
import android.location.Location
import android.location.LocationManager
import android.os.Bundle
import android.os.Looper
import pytauri.Call
import pytauri.Command
import pytauri.Plugin
import pytauri.PluginException

/** `pytauri_wheel.location`, without Google's services. */
@SuppressLint("MissingPermission")
class LocationPlugin : Plugin() {
  private val manager get() = context.getSystemService(LocationManager::class.java)

  private fun json(location: Location) = mapOf(
    "latitude" to location.latitude,
    "longitude" to location.longitude,
    "accuracy" to location.accuracy,
    "altitude" to if (location.hasAltitude()) location.altitude else null,
    "speed" to if (location.hasSpeed()) location.speed else null,
    "time" to location.time / 1000.0,
  )

  /** The user may only give an approximate location. */
  @Command
  fun permission(): Boolean {
    requestPermissions(ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION)
    return hasPermission(ACCESS_COARSE_LOCATION)
  }

  /** The network is quick, indoors too; the GPS is precise. */
  private fun providers(): List<String> {
    if (!hasPermission(ACCESS_COARSE_LOCATION)) throw PluginException("location is not allowed")
    val wanted = mutableListOf(LocationManager.NETWORK_PROVIDER)
    if (hasPermission(ACCESS_FINE_LOCATION)) wanted += LocationManager.GPS_PROVIDER
    return manager.getProviders(true).filter { it in wanted }
      .ifEmpty { throw PluginException("location is turned off") }
  }

  @Command
  fun watch(call: Call) {
    val listener = object : android.location.LocationListener {
      override fun onLocationChanged(location: Location) = call.send(json(location))

      // abstract before Android 11
      override fun onProviderEnabled(provider: String) {}

      override fun onProviderDisabled(provider: String) {}

      @Deprecated("Deprecated in Java")
      override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
    }
    val providers = providers()
    val interval = call.long("interval")
    val distance = call.double("distance").toFloat()
    for (provider in providers) {
      manager.requestLocationUpdates(provider, interval, distance, listener, Looper.getMainLooper())
    }
    call.onClose { manager.removeUpdates(listener) }
    // at once, maybe old
    providers.mapNotNull(manager::getLastKnownLocation).maxByOrNull { it.time }?.let { call.send(json(it)) }
  }
}
