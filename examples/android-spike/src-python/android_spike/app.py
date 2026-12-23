# Spike app: Python owns the Tauri event loop, same model as `examples/tauri-app`
# (`builder_factory().build(...)` then `run_return()`), but on Android.
import ctypes
import sys

from anyio.from_thread import start_blocking_portal
from pytauri import builder_factory, context_factory
from pytauri.ipc import Commands

commands = Commands(experimental_gen_ts=False)


def _log(msg: str) -> None:
    # Android discards stdout; logcat tag PYTAURI_SPIKE
    ctypes.CDLL("liblog.so").__android_log_write(4, b"PYTAURI_SPIKE", msg.encode())


@commands.command()
async def ping() -> str:
    _log("ping called")
    return f"pong from Python {sys.version.split()[0]} on Android"


def main() -> int:
    _log("app.main: start portal")
    with start_blocking_portal("asyncio") as portal:
        _log("app.main: build")
        app = builder_factory().build(
            context=context_factory(),
            invoke_handler=commands.generate_handler(portal),
        )
        _log("app.main: run_return")
        code = app.run_return()
        _log(f"app.main: run_return -> {code}")
        return code
