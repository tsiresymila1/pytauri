"""`pytauri_wheel.testing.invoke`: a command runs without a window, like from the frontend."""

import pytest
from pydantic import BaseModel
from pytauri_wheel.lib import AppHandle, Commands, InvokeException
from pytauri_wheel.testing import invoke


class Greet(BaseModel):
    name: str


class Greeting(BaseModel):
    text: str


commands = Commands()


@commands.command()
async def greet(body: Greet) -> Greeting:
    if not body.name:
        raise InvokeException("empty name")
    return Greeting(text=f"Hello, {body.name}!")


@commands.command()
async def whoami(app_handle: AppHandle) -> Greeting:
    return Greeting(text=type(app_handle).__name__)


def test_invoke_round_trip() -> None:
    assert invoke(commands, "greet", {"name": "Ada"}) == {"text": "Hello, Ada!"}


def test_invoke_injects_states(app_handle: AppHandle) -> None:
    assert invoke(commands, "whoami", app_handle=app_handle) == {"text": "MagicMock"}


def test_invoke_rejection_raises() -> None:
    with pytest.raises(InvokeException):
        invoke(commands, "greet", {"name": ""})


def test_unknown_command() -> None:
    with pytest.raises(KeyError, match="no command `nope`"):
        invoke(commands, "nope")
