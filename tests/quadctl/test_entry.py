import json
import runpy
from pathlib import Path
from unittest import mock

import pytest

import quadctl
from quadctl import cli
from quadctl.lib.cli import Action, Request
from tests.quadctl.lib.helpers import quadlet


def test_cli_plan(tmp_path, capsys):
    """The plan subcommand prints a JSON plan and returns 0."""
    quadlet(tmp_path / "foo" / "foo.container")
    request = Request(
        library_root=tmp_path,
        containers=frozenset({"foo"}),
        itemize=">f+++++++++ foo/foo.container",
    )
    with mock.patch("quadctl.parse_arguments") as parse:
        parse.return_value = (Action.PLAN, request)
        assert cli() == 0
    assert json.loads(capsys.readouterr().out) == {
        "restart": [],
        "start": ["foo.service"],
        "remove": [],
    }


def test_cli_validate_clean(tmp_path, capsys):
    """The validate subcommand returns 0 when there are no violations."""
    quadlet(tmp_path / "foo" / "foo.container")
    request = Request(library_root=tmp_path, containers=frozenset({"foo"}), itemize="")
    with mock.patch("quadctl.parse_arguments") as parse:
        parse.return_value = (Action.VALIDATE, request)
        assert cli() == 0
    assert json.loads(capsys.readouterr().out) == {"violations": []}


def test_cli_validate_violations(tmp_path, capsys):
    """The validate subcommand reports violations on stderr and returns 1."""
    quadlet(
        tmp_path / "foo" / "foo.container", {"Unit": (("Requires", "bar.service"),)}
    )
    quadlet(tmp_path / "bar" / "bar.container")
    request = Request(library_root=tmp_path, containers=frozenset({"foo"}), itemize="")
    with mock.patch("quadctl.parse_arguments") as parse:
        parse.return_value = (Action.VALIDATE, request)
        assert cli() == 1
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {
        "violations": ["foo.service requires bar.service which is not enabled"]
    }
    assert "foo.service requires bar.service which is not enabled" in captured.err


def test_cli_main_entry(tmp_path):
    """The ``if __name__ == "__main__"`` guard exits with ``cli()``'s code."""
    request = Request(library_root=tmp_path, containers=frozenset(), itemize="")
    with (
        mock.patch(
            "quadctl.lib.cli.parse_arguments", return_value=(Action.PLAN, request)
        ),
        pytest.raises(SystemExit) as exc,
    ):
        runpy.run_path(str(Path(quadctl.__file__).resolve()), run_name="__main__")
    assert exc.value.code == 0
