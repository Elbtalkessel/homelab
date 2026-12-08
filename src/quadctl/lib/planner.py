from collections.abc import Iterable
from dataclasses import asdict, dataclass
from graphlib import CycleError, TopologicalSorter

from quadctl.lib.parser import Action, parse_itemize_lines
from quadctl.lib.quadlet import QuadletIndex


@dataclass
class Plan:
    restart: list[str]
    start: list[str]
    remove: list[str]

    def to_dict(self) -> dict[str, list[str]]:
        return asdict(self)


def build_plan(index: QuadletIndex, itemize: Iterable[str]) -> Plan:
    restart: set[str] = set()
    start: set[str] = set()
    remove: set[str] = set()

    for action, path in parse_itemize_lines(itemize):
        quadlet = index.by_relpath(path)
        if quadlet is not None:
            if action == Action.DELETED:
                remove.add(quadlet.unit)
            elif quadlet.kind in ("container", "kube"):
                (start if action == Action.ADDED else restart).add(quadlet.unit)
            else:
                if action == Action.ADDED:
                    start.add(quadlet.unit)
                else:
                    # When changed, restart the unit and dependencies.
                    restart.add(quadlet.unit)
                    restart |= index.dependents(quadlet.unit)
        elif action != Action.DELETED:
            # A non-quadlet file (config under etc/, script, …): restart the
            # containers that mount it.
            restart |= index.containers_mounting(path)

    # A unit that is both newly added and a dependent of a changed resource is
    # not running yet — start it, don't bounce it.
    restart -= start

    return Plan(
        restart=sorted(restart),
        start=sorted(start),
        remove=_stop_order(index, remove),
    )


def _stop_order(index: QuadletIndex, units: set[str]) -> list[str]:
    """Order ``units`` so consumers stop before their dependencies.

    Falls back to alphabetical order if the dependency graph is cyclic (which
    systemd would reject anyway).
    """
    if not units:
        return []
    sorter: TopologicalSorter[str] = TopologicalSorter()
    for unit in units:
        quadlet = index.by_unit(unit)
        deps = {d for d in quadlet.requires if d in units} if quadlet else set()
        sorter.add(unit, *deps)
    try:
        # static_order() yields dependencies first; reverse for stop order.
        return list(reversed(list(sorter.static_order())))
    except CycleError:
        return sorted(units)
