package pytauri.host

import pytauri.HostActivity

class MainActivity : HostActivity() {
  override val backgroundColor: String? = {{color}}
  override val edgeToEdge = {{edge_to_edge}}
}
