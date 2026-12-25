---
outline: [2, 3]
---

# pytauri_wheel.biometric

Check that the user is the owner of the phone: fingerprint, face, or its code.

```toml
# app.toml
[plugins.biometric]
```

```python
from pytauri_wheel import biometric

if await biometric.authenticate("Open the safe"): ...
```

## authenticate <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-biometric-authenticate}

```python
async def authenticate(reason: str) -> bool
```

Ask the user, who reads `reason`; whether it is them.

## available <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-biometric-available}

```python
async def available() -> bool
```

Whether the phone has a fingerprint, a face or a code to check.
