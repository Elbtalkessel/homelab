from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Literal

from quadctl.lib.quadlet import Quadlet

type Section = Literal["Unit", "Install", "Service", "Container"]
type Unit = dict[Section, Iterable[tuple[str, str]]]


def quadlet(path: Path, description: Unit | None = None) -> Quadlet:
    path.parent.mkdir(exist_ok=True)
    lines = []
    for section, kv in (description or {}).items():
        lines.append(f"[{section}]")
        for key, value in kv:
            lines.append(f"{key}={value}")
    with open(path, "w") as f:
        f.writelines(lines)
    path.write_text("\n".join(lines))
    return Quadlet(path, path.name)


type RsyncAction = Literal["<", ">", "c", "h", "."]
type RsyncFileType = Literal["f", "d", "L", "D", "S"]


@dataclass(frozen=True)
class RsyncChange:
    # only covers a bare minimum we care about, not
    # an actual specification of the format.
    checksum: bool = field(default=False, metadata={"v": "c"})
    size: bool = field(default=False, metadata={"v": "s"})
    ctime: bool = field(default=False, metadata={"v": "t"})
    perms: bool = field(default=False, metadata={"v": "p"})
    owner: bool = field(default=False, metadata={"v": "o"})
    group: bool = field(default=False, metadata={"v": "g"})
    rsrvd: bool = field(default=False, metadata={"v": "u"})
    acl: bool = field(default=False, metadata={"v": "a"})
    extnd: bool = field(default=False, metadata={"v": "x"})

    @property
    def changes(self) -> str:
        ret = ""
        for f in fields(self):
            if getattr(self, f.name):
                ret += f.metadata["v"]
            else:
                ret += "."
        return ret

    def itemize(
        self,
        fname: str,
        *,
        deletion: bool = False,
        action: RsyncAction = ">",
        ftype: RsyncFileType = "f",
    ):
        if deletion:
            return f"*deleting {fname}"
        changes = self.changes
        if changes == ("." * len(fields(self))):
            return f"{action}{ftype}{'+' * len(fields(self))} {fname}"
        return f"{action}{ftype}{changes} {fname}"
