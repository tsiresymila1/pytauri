"""Secrets in the OS keychain for pytauri-next apps.

Keychain (macOS), Credential Manager (Windows) or Secret Service (Linux), through the
`keyring` package: `pip install "pytauri-next[keyring]"`.

```toml
[plugins.keyring]
# service = "com.example.my-app"   # default: the app's identifier
```

```ts
await api.keyringSet({ key: "token", value: "s3cret" });
const token = await api.keyringGet({ key: "token" }); // "s3cret", or null
```

!!! warning
    The frontend can read every secret of the app's service. Only install this plugin
    if your frontend is trusted (it ships with your app and loads no remote content).
"""

from typing import Any, Optional

from anyio import to_thread
from pydantic import BaseModel

from pytauri_utils.plugin import Plugin

__all__ = ["Keyring", "Secret", "SecretKey"]


class SecretKey(BaseModel):
    """Body of `keyring:get` and `keyring:delete`."""

    key: str


class Secret(SecretKey):
    """Body of `keyring:set`."""

    value: str


class Keyring(Plugin):
    """Secrets of the app in the OS keychain, under the service `service`."""

    def __init__(
        self,
        name: str = "keyring",
        *,
        service: Optional[str] = None,
        app_config: Optional[dict[str, Any]] = None,
    ) -> None:
        """Create the plugin.

        Args:
            name: the command prefix.
            service: the keychain service; default: the `identifier` of `app_config`.
            app_config: the app config (`app.toml`, passed by `pytauri_wheel.lib.plugins`).
        """
        super().__init__(name)
        if service is None and app_config:
            service = app_config.get("identifier")
        if not service:
            raise ValueError(
                "Keyring needs `service` or an app config with an `identifier`"
            )
        self.service: str = str(service)
        self.command("get")(self.get)
        self.command("set")(self.set)
        self.command("delete")(self.delete)

    @staticmethod
    def _keyring() -> Any:
        try:
            import keyring  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        except ImportError as e:
            raise RuntimeError(
                'the keyring plugin needs the keyring package: pip install "pytauri-next[keyring]"'
            ) from e
        return keyring

    async def get(self, body: SecretKey) -> Optional[str]:
        """`keyring:get`: the secret, or `null`."""
        return await to_thread.run_sync(
            self._keyring().get_password, self.service, body.key
        )

    async def set(self, body: Secret) -> None:
        """`keyring:set`: store a secret."""
        await to_thread.run_sync(
            self._keyring().set_password, self.service, body.key, body.value
        )

    async def delete(self, body: SecretKey) -> bool:
        """`keyring:delete`: remove a secret; `false` if there was none."""
        keyring = self._keyring()

        def delete() -> bool:
            try:
                keyring.delete_password(self.service, body.key)
            except keyring.errors.PasswordDeleteError:
                return False
            return True

        return await to_thread.run_sync(delete)
