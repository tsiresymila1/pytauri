"""The typed TypeScript client of the app's commands (`pytauri-next gen-ts`).

Runs in the app's environment:
`python -m pytauri_next_cli._gents APP OUT_DIR JSON2TS [API_MODULE]`.
It imports the app's package, collects the `Commands(experimental_gen_ts=True)` it
defines (with the commands of the Python plugins installed into them) and writes
`OUT_DIR/apiClient.ts` and `OUT_DIR/_apiTypes.d.ts`.
"""

from __future__ import annotations

import importlib
import os
import re
import sys
from typing import Any

__all__ = ["collect", "generate", "js_name"]


def js_name(command: str) -> str:
    """`greet_to_person` -> `greetToPerson`, `store:get` -> `storeGet`."""
    from pydantic.alias_generators import to_camel  # noqa: PLC0415

    return to_camel(re.sub(r"[^0-9A-Za-z_]+", "_", command))


def collect(package: str) -> dict[str, Any]:
    """The recorded commands of every `Commands` in the modules of `package`."""
    from pytauri.ipc import Commands  # noqa: PLC0415

    found: dict[str, Any] = {}
    for name, module in list(sys.modules.items()):
        if name != package and not name.startswith(f"{package}."):
            continue
        for value in list(vars(module).values()):
            if isinstance(value, Commands):
                found.update(getattr(value, "_experimental_gen_ts", None) or {})
    return found


def generate(package: str, out_dir: str, json2ts: str, api_module: str = "") -> int:
    """Write the client of `package`'s commands into `out_dir`; returns their number."""
    import anyio  # noqa: PLC0415
    from pytauri._gen_ts import gen_ts  # noqa: PLC0415

    commands = collect(package)
    if commands:

        async def run() -> None:
            await gen_ts(
                commands,
                out_dir,
                json2ts,
                cmd_alias=js_name,
                api_module=api_module or None,
            )

        anyio.run(run)
    return len(commands)


def main() -> int:
    app, out_dir, json2ts = sys.argv[1:4]
    api_module = sys.argv[4] if len(sys.argv) > 4 else ""
    os.environ.setdefault("_PYTAURI_DIST", "pytauri-next-wheel")
    sys.path.insert(0, os.getcwd())
    package = app.partition(":")[0].split(".")[0]
    importlib.import_module(app.partition(":")[0])
    count = generate(package, out_dir, json2ts, api_module)
    if not count:
        print(
            f"no command found: create them with `Commands(experimental_gen_ts=True)` in {package}",
            file=sys.stderr,
        )
        return 1
    print(
        f"\033[36m[pytauri-next]\033[0m TypeScript client of {count} commands in {out_dir}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
