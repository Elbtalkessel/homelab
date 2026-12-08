import enum
from collections.abc import Iterable

_NEW_FILE_FLAGS = "+" * 9  # a brand-new file itemizes as ``>f+++++++++``


class Action(enum.IntEnum):
    ADDED = enum.auto()
    CHANGED = enum.auto()
    DELETED = enum.auto()


def parse_itemize(line: str) -> tuple[Action, str] | None:
    """Parse one itemize line into ``(action, path)``.

    Actions: ``added``, ``changed``, ``deleted``. Returns ``None`` for lines
    that are not a transferred/deleted *file* (directory entries, attribute
    churn, blank lines).
    """
    line = line.rstrip("\n")
    fields = line.split(None, 1)
    if not fields:
        return None
    token = fields[0]
    path = fields[1].strip() if len(fields) > 1 else ""

    if token.startswith("*deleting"):
        return (Action.DELETED, path)
    if token.startswith((">f", "<f")):
        if not path or path.endswith("/"):
            return None
        return (Action.ADDED if token[2:] == _NEW_FILE_FLAGS else Action.CHANGED, path)
    return None


def parse_itemize_lines(lines: Iterable[str]) -> list[tuple[Action, str]]:
    return [parsed for parsed in (parse_itemize(line) for line in lines) if parsed]
