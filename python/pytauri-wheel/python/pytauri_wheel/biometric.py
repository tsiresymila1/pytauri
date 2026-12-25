"""Check that the user is the owner of the phone: fingerprint, face, or its code.

```toml
# app.toml
[plugins.biometric]
```

```python
from pytauri_wheel import biometric

if await biometric.authenticate("Open the safe"): ...
```
"""

from pytauri_wheel.android import IS_ANDROID, AndroidPlugin

__all__ = ["authenticate", "available"]

_android = AndroidPlugin("pytauri-biometric")


async def available() -> bool:
    """Whether the phone has a fingerprint, a face or a code to check."""
    return IS_ANDROID and bool(await _android.call("available"))


async def authenticate(reason: str) -> bool:
    """Ask the user, who reads `reason`; whether it is them."""
    return bool(await _android.call("authenticate", {"reason": reason}))
