import argparse
import enum
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def _coerce_itemize(value: Any) -> str:
    """Normalize the ``itemize`` field to a multi-line string.

    Ansible may hand it over as a string (``stdout``) or a list of lines
    (``stdout_lines``).
    """
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(line) for line in value)
    return str(value)


@dataclass
class Request:
    """Resolved input for either subcommand."""

    library_root: Path
    containers: frozenset[str]
    itemize: str = ""

    @classmethod
    def from_stdin(self) -> Request:
        value = sys.stdin.read()
        try:
            data = json.loads(value)
            root = Path(data["library_root"])
            containers = data["containers"]
            itemize = _coerce_itemize(data.get("itemize", ""))
        except KeyError as exc:
            raise ValueError(f"missing JSON key: {exc.args[0]}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON: {exc}") from exc
        if not isinstance(containers, list):
            raise TypeError("'containers' must be a list")
        return Request(
            library_root=root, containers=frozenset(containers), itemize=itemize
        )

    @classmethod
    def from_args(self, value: Flags) -> Request:
        with open(value.containers) as f:
            data = yaml.safe_load(f.read())
        if not isinstance(data, dict) or not isinstance(data.get("containers"), list):
            raise TypeError(f"no 'containers' list in {value.containers}")

        # Exist only on the `plan` action.
        itemize = getattr(value, "itemize", "")
        if itemize == "-":
            itemize = sys.stdin.read()

        return Request(
            library_root=Path(value.library_root),
            containers=frozenset(data["containers"]),
            itemize=itemize,
        )


class Action(enum.StrEnum):
    PLAN = "plan"
    VALIDATE = "validate"


class Flags(argparse.Namespace):
    stdin: bool
    library_root: str
    containers: str
    command: Action
    itemize: str


def parse_arguments(argv: list[str] | None = None) -> tuple[Action, Request]:
    parser = argparse.ArgumentParser(
        prog="quadctl",
        description="Plan and validate a Podman Quadlet deployment.",
    )
    parser.add_argument(
        "-s",
        "--stdin",
        default=False,
        action="store_true",
        help=("if set, use stdin for configuration."),
    )
    parser.add_argument(
        "-l",
        "--library-root",
        default="ansible/roles/quadlet/templates/containers",
        metavar="DIR",
        help=(
            "quadlet library root (default: %(default)s). Supplying -c/-d "
            "switches to itemize-on-stdin mode."
        ),
    )
    parser.add_argument(
        "-c",
        "--containers",
        default="ansible/roles/quadlet/defaults/main.yaml",
        metavar="FILE",
        help=(
            "defaults file whose 'containers:' key holds the enabled set "
            "(default: %(default)s)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    plan_parser = sub.add_parser(
        Action.PLAN, help="translate itemize output into a plan"
    )
    plan_parser.add_argument(
        "itemize",
        nargs="?",
        default="-",
        metavar="ITEMIZE",
        help="itemize string, or '-' for stdin (default: -)",
    )

    sub.add_parser(Action.VALIDATE, help="check the enabled set for dangling deps")

    args = parser.parse_args(argv, Flags())

    if args.stdin:
        return args.command, Request.from_stdin()
    return args.command, Request.from_args(args)
