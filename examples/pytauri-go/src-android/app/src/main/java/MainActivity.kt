package pytauri.host

import java.io.File
import org.json.JSONObject
import pytauri.HostActivity

/** The bars of Android are those of the app that starts, else white or black for our page. */
class MainActivity : HostActivity() {
  /** What `client.py` wrote for this start. Read once: `run` is then turned off. */
  private val session by lazy {
    try {
      JSONObject(File(filesDir, "go/session.json").readText()).takeIf { it.optBoolean("run") }
    } catch (_: Exception) {
      null // nothing was opened yet
    }
  }

  override val backgroundColor: String?
    get() = session?.optString("color")?.takeIf { Regex("#[0-9a-fA-F]{6}").matches(it) }

  override val edgeToEdge get() = session?.optBoolean("edge_to_edge") ?: false
}
