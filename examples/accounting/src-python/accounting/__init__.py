"""Accounting: double-entry bookkeeping in a native-looking window (pytauri-next).

Layers: `services` (business rules, plain Python), `api` (pytauri commands), `db` and
`models` (SQLModel storage). The entry point is `app.main`.
"""

from accounting.app import main

__all__ = ["main"]
