"""Android features written in Kotlin, called from Python: see [pytauri_wheel.mobile][].

An `AndroidPlugin` is a [MobilePlugin][pytauri_wheel.mobile.MobilePlugin], which also works on
iOS, with the permissions of Android.
"""

from pytauri_wheel.mobile import IS_ANDROID, MobilePlugin, MobilePluginError

__all__ = ["IS_ANDROID", "AndroidPlugin", "AndroidPluginError"]

AndroidPluginError = MobilePluginError


class AndroidPlugin(MobilePlugin):
    """The Kotlin plugin `name`, as declared in its `plugin.toml`."""

    async def request_permission(self, *names: str) -> bool:
        """Ask the user for permissions (`android.permission.CAMERA`), if needed.

        `plugin.toml` lists them too. Android shows its dialog the first times only;
        returns whether they are granted.
        """
        return bool(await self.call("requestPermission", {"names": list(names)}))
