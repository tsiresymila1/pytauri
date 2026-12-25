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

from pytauri_wheel.mobile import IS_MOBILE, MobilePlugin

__all__ = ["authenticate", "available"]

_native = MobilePlugin("pytauri-biometric")


async def available() -> bool:
    """Whether the phone has a fingerprint, a face or a code to check."""
    return IS_MOBILE and bool(await _native.call("available"))


async def authenticate(reason: str) -> bool:
    """Ask the user, who reads `reason`; whether it is them."""
    return bool(await _native.call("authenticate", {"reason": reason}))
