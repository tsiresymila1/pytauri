"""The commands, called the way the page calls them.

The scene commands need a real app (its cache directory): `services/` tests cover them.
"""

import pytest
from pytauri.ipc import InvokeException
from pytauri_wheel import Commands
from pytauri_wheel.testing import invoke


def test_export_without_begin(commands: Commands) -> None:
    with pytest.raises(InvokeException, match="no export"):
        invoke(commands, "export_finish")
