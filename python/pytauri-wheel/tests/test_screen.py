"""`screen`, on a computer: checked, and without effect; its commands for the page."""

import asyncio
from typing import Any, cast

import pytest
from pytauri_wheel import lib, screen


def test_values_are_checked() -> None:
    asyncio.run(screen.set_bars("#17191c"))
    asyncio.run(screen.set_bars(None))
    asyncio.run(screen.set_orientation("landscape"))
    with pytest.raises(ValueError, match="#17191c"):
        asyncio.run(screen.set_bars("red"))
    with pytest.raises(ValueError, match="auto, portrait, landscape"):
        asyncio.run(screen.set_orientation(cast("Any", "sideways")))


def test_the_page_has_commands_that_the_app_does_not_list() -> None:
    names = {"screen:set_bars", "screen:set_fullscreen", "screen:set_orientation"}
    assert set(lib._built_in_commands()) == names
