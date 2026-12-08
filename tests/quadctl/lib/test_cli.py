import json
from pathlib import Path
from typing import Any
from unittest import mock
from unittest.mock import MagicMock

import pytest
import yaml

from quadctl.lib.cli import Action, _coerce_itemize, parse_arguments


@pytest.fixture
def stdin_read():
    with mock.patch("sys.stdin.read") as sys_stdin_read:
        yield sys_stdin_read


def test_bare_call():
    """An action is required."""
    with mock.patch("sys.exit") as sys_exit:
        sys_exit.side_effect = AssertionError()
        with pytest.raises(AssertionError):
            parse_arguments()
        sys_exit.assert_called_once_with(2)


def test_coerce_itemize_non_string_non_list():
    """A non-string, non-list itemize value is stringified."""
    assert _coerce_itemize(123) == "123"


def test_invalid_stdin(stdin_read: MagicMock):
    """-s flag requires a valid stdin."""
    stdin_read.return_value = ""
    with pytest.raises(ValueError) as exc:
        parse_arguments(["-s", "plan"])
    exc.match("^invalid JSON")


def test_incomplete_stdin(stdin_read: MagicMock):
    """-s flag requires json stdin."""
    stdin_read.return_value = "{}"
    with pytest.raises(ValueError) as exc:
        parse_arguments(["-s", "plan"])
    exc.match("^missing JSON key")


def test_bad_stdin_invalid_containers_type(stdin_read: MagicMock):
    """containers in stdin json should be a list"""
    stdin_read.return_value = json.dumps({"containers": "", "library_root": "."})
    with pytest.raises(TypeError) as exc:
        parse_arguments(["-s", "plan"])
    exc.match("'containers' must be a list")


def test_stdin_itemize_converted_to_string(stdin_read: MagicMock):
    """supports itemize as a list of strings"""
    stdin_read.return_value = json.dumps(
        {
            "containers": [],
            "library_root": ".",
            "itemize": ["<f" + "+" * 9 + " foo.txt", "<f" + "+" * 9 + " bar.txt"],
        }
    )
    action, request = parse_arguments(["-s", "plan"])
    assert action == Action.PLAN
    assert isinstance(request.itemize, str)


def test_args_defaults():
    """in argv mode all flags are optional"""
    action, request = parse_arguments(["validate"])
    assert action == Action.VALIDATE
    assert request.library_root == Path("ansible/roles/quadlet/templates/containers")


@pytest.mark.parametrize("content", ([], {}))
def test_args_defaults_yaml_invalid(tmp_path: Path, content: Any):
    """invalid content of the provided yaml file"""
    p = tmp_path / "main.yaml"
    with open(p, "w") as f:
        f.write(yaml.safe_dump(content))
    with pytest.raises(TypeError) as exc:
        parse_arguments(["-c", str(p), "validate"])
    exc.match("^no 'containers' list")


def test_args_defaults_yaml_containers_is_not_list(tmp_path: Path):
    """containers from the defaults yaml isn't a list"""
    p = tmp_path / "main.yaml"
    with open(p, "w") as f:
        f.write(yaml.safe_dump({"containers": "abc"}))
    with pytest.raises(TypeError) as exc:
        parse_arguments(["-c", str(p), "validate"])
    exc.match("^no 'containers' list")


def test_plan_supports_itemize_as_a_string():
    """itemize can be passed as a string"""
    _, request = parse_arguments(["plan", "<f+++++++++ foo.txt"])
    assert request.itemize == "<f+++++++++ foo.txt"


def test_plan_supports_itemize_by_default(stdin_read: MagicMock):
    """stdin and arguments can be mixed"""
    stdin_read.return_value = "<f+++++++++ foo.txt"
    _, request = parse_arguments(["plan"])
    assert request.itemize == "<f+++++++++ foo.txt"
