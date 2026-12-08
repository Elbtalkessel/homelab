import itertools
import re
from collections.abc import Container, Iterable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

# ``Network=`` values that are podman built-ins, never quadlet references.
BUILTIN_NETWORKS = {"host", "none", "bridge", "slirp4netns", "pasta"}
# Map a quadlet file suffix to the generated unit-name suffix. ``.container``
# and ``.kube`` both generate a bare ``<stem>.service``.
UNIT_SUFFIX = {
    ".container": "",
    ".kube": "",
    ".volume": "-volume",
    ".network": "-network",
    ".image": "-image",
    ".pod": "-pod",
}


# Dependency-creating [Unit] directives. Ordering-only directives (After=,
# Before=, Conflicts=) are deliberately excluded: a missing ordering hint does
# not break a consumer, a missing Requires=/Wants=/PartOf=/BindsTo= does.
_DEPENDENCY_KEYS = "Requires|Wants|Requisite|BindsTo|PartOf|Upholds"

RE_DEPENDS_ON = re.compile(
    rf"^\s*(?:{_DEPENDENCY_KEYS})\s*=\s*(?P<names>.+?)\s*$", re.MULTILINE
)
# ``Volume=ref:dest`` and ``Network=ref`` — the ref is the token before the
# first ``:`` (or whitespace), which is either a quadlet name or an ignored
# host path / built-in network.
RE_VOLUME_REF = re.compile(r"^\s*Volume\s*=\s*(?P<ref>[^:\s]+)", re.MULTILINE)
RE_NETWORK_REF = re.compile(r"^\s*Network\s*=\s*(?P<ref>[^:\s]+)", re.MULTILINE)
# File suffixes the podman quadlet generator turns into systemd units.
QUADLET_SUFFIXES = {".container", ".volume", ".network", ".image", ".pod", ".kube"}


@dataclass(frozen=True)
class Quadlet:
    """A single quadlet source file.

    ``path`` is the absolute on-disk location; ``relpath`` is the path
    relative to the library root (matching the rsync itemize output).
    """

    path: Path
    relpath: str

    @cached_property
    def text(self) -> str:
        return self.path.read_text()

    @property
    def kind(self) -> str:
        """``container``, ``volume``, ``network``, ``image``, ``pod``, ``kube``."""
        return self.path.suffix.lstrip(".")

    @property
    def name(self) -> str:
        """File stem — the quadlet's logical name (``foo`` from ``foo.container``)."""
        return self.path.stem

    @property
    def unit(self) -> str:
        """The systemd unit the generator emits for this quadlet."""
        return f"{self.name}{UNIT_SUFFIX[self.path.suffix]}.service"

    @cached_property
    def requires(self) -> frozenset[str]:
        """Unit names this quadlet depends on.

        Explicit ``[Unit]`` dependencies plus the implicit references the
        generator rewrites (``Volume=foo.volume`` -> ``foo-volume.service``,
        ``Network=foo.network`` -> ``foo-network.service``), all normalized to
        unit names. ``podman.socket`` / ``network-online.target`` / host paths
        are left as-is so callers can tell them apart from quadlet units.
        """
        deps: set[str] = set(
            itertools.chain.from_iterable(
                m.group("names").split() for m in RE_DEPENDS_ON.finditer(self.text)
            )
        )
        for m in RE_VOLUME_REF.finditer(self.text):
            ref = m.group("ref")
            if ref.endswith(".volume"):
                deps.add(ref[: -len(".volume")] + "-volume.service")
        for m in RE_NETWORK_REF.finditer(self.text):
            ref = m.group("ref")
            if ref in BUILTIN_NETWORKS:
                continue
            if ref.endswith(".network"):
                deps.add(ref[: -len(".network")] + "-network.service")
            elif ref.endswith(".container"):
                deps.add(ref[: -len(".container")] + ".service")
        return frozenset(deps)

    @cached_property
    def mounts(self) -> tuple[str, ...]:
        """Relative source paths this ``.container`` mounts via ``Volume=./...``.

        Resolved against the quadlet's directory, e.g. ``invidious/etc/db/config``
        for ``Volume=./etc/db/config:...`` in ``invidious/invidious-db.container``.
        Non-containers return an empty tuple.
        """
        if self.kind != "container":
            return ()
        base = Path(self.relpath).parent
        mounts = []
        for m in RE_VOLUME_REF.finditer(self.text):
            ref = m.group("ref")
            if ref.startswith(("./", "../")):
                mounts.append((base / ref).as_posix())
        return tuple(mounts)


class QuadletIndex:
    """All quadlet files under a library root, indexed by unit and relpath."""

    def __init__(self, quadlets: Iterable[Quadlet], enabled_sets: Container[str]):
        self._quadlets = quadlets
        self._by_unit = {q.unit: q for q in self._quadlets}
        self._by_relpath = {q.relpath: q for q in self._quadlets}
        self.enabled_quadlets = [
            q for q in quadlets if _is_enabled_quadlet(q, enabled_sets)
        ]

    @classmethod
    def load(cls, root: Path, enabled_sets: Container[str] = ()) -> QuadletIndex:
        root = root.resolve()
        quadlets = []
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.suffix in QUADLET_SUFFIXES:
                quadlets.append(Quadlet(path=p, relpath=p.relative_to(root).as_posix()))
        return cls(quadlets, enabled_sets)

    def by_unit(self, unit: str) -> Quadlet | None:
        return self._by_unit.get(unit)

    def by_relpath(self, relpath: str) -> Quadlet | None:
        return self._by_relpath.get(relpath)

    @property
    def all_units(self) -> set[str]:
        return set(self._by_unit)

    def dependents(self, unit: str) -> set[str]:
        """Enabled units that directly depend on ``unit`` (reverse closure)."""
        return {q.unit for q in self.enabled_quadlets if unit in q.requires}

    def containers_mounting(self, relpath: str) -> set[str]:
        """Units of enabled containers whose ``Volume=./...`` covers ``relpath``."""
        units: set[str] = set()
        for q in self.enabled_quadlets:
            for mount in q.mounts:
                if relpath == mount or relpath.startswith(mount + "/"):
                    units.add(q.unit)
        return units


def _is_enabled_quadlet(q: Quadlet, enabled_services: Container[str]) -> bool:
    # ``public.network`` sits at the library root and is always synced.
    if q.relpath == "public.network":
        return True
    top = q.relpath.split("/", 1)[0]
    return top in enabled_services
