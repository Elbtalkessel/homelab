from pathlib import Path

import pytest

from quadctl.lib.planner import Plan, build_plan
from quadctl.lib.quadlet import QuadletIndex
from tests.quadctl.lib.helpers import RsyncChange, quadlet


def test_plan_to_dict():
    """Plan serializes its three lists under their field names."""
    plan = Plan(restart=["a"], start=["b"], remove=["c"])
    assert plan.to_dict() == {"restart": ["a"], "start": ["b"], "remove": ["c"]}


def test_restart_changed_units(tmp_path: Path):
    """Changed units are queued for restart."""
    quadlet(tmp_path / "foo.container")
    v = build_plan(
        QuadletIndex.load(tmp_path),
        [RsyncChange(owner=True).itemize("foo.container")],
    )
    assert "foo.service" in v.restart
    assert len(v.start) == 0
    assert len(v.remove) == 0


def test_start_new_units(tmp_path: Path):
    """New units are queued for start."""
    quadlet(tmp_path / "foo.container")
    v = build_plan(
        QuadletIndex.load(tmp_path), [RsyncChange().itemize("foo.container")]
    )
    assert "foo.service" in v.start
    assert len(v.restart) == 0
    assert len(v.remove) == 0


def test_starting_and_restarting_depdendand_services(tmp_path: Path):
    quadlet(
        tmp_path / "foo" / "foo.container",
        {"Unit": (("Requires", "bar.service"),)},
    )
    quadlet(
        tmp_path / "bar" / "bar.container",
        {"Container": (("Volume", "bar.volume:/data"),)},
    )
    quadlet(tmp_path / "bar" / "bar.volume")
    v = build_plan(
        QuadletIndex.load(tmp_path, ("foo", "bar")),
        [
            RsyncChange().itemize("foo/foo.container"),
            RsyncChange(ctime=True).itemize("bar/bar.container"),
            RsyncChange().itemize("bar/bar.volume"),
        ],
    )
    assert "bar.service" in v.restart
    assert "foo.service" in v.start
    assert "bar-volume.service" in v.start


def test_restart_containers_when_mounts_changes(tmp_path: Path):
    """Queues service restart when its host mount dependency changes."""
    quadlet(
        tmp_path / "foo" / "foo.container", {"Container": (("Volume", "./etc:/data"),)}
    )
    v = build_plan(
        QuadletIndex.load(tmp_path, ("foo",)),
        [RsyncChange().itemize("foo/etc/some.txt")],
    )
    assert "foo.service" in v.restart


@pytest.mark.parametrize(
    "k,v,t",
    (
        ("Network", "foo", "network"),
        ("Volume", "foo", "volume"),
    ),
)
def test_on_dependency_change_restart_dependand_container(
    tmp_path: Path, k: str, v: str, t: str
):
    """Queues service restart when its network or volume dependency changes."""
    quadlet(tmp_path / "foo" / f"{v}.{t}")
    quadlet(tmp_path / "foo" / "foo.container", {"Container": ((k, f"{v}.{t}"),)})
    plan = build_plan(
        QuadletIndex.load(tmp_path, ("foo",)),
        [RsyncChange(ctime=True).itemize(f"foo/{v}.{t}")],
    )
    assert f"{v}-{t}.service" in plan.restart
    assert "foo.service" in plan.restart


def test_remove_single_unit(tmp_path: Path):
    """Queues service stop."""
    quadlet(tmp_path / "foo" / "foo.container")
    plan = build_plan(
        QuadletIndex.load(tmp_path, ("foo")),
        [RsyncChange().itemize("foo/foo.container", deletion=True)],
    )
    assert "foo.service" in plan.remove


def test_remove_multiple_units_stop_order(tmp_path: Path):
    """Stops dependand container in order."""
    quadlet(tmp_path / "foo" / "foo.container")
    quadlet(
        tmp_path / "foo" / "bar.container", {"Unit": (("Requires", "foo.service"),)}
    )
    quadlet(
        tmp_path / "foo" / "baz.container", {"Unit": (("Requires", "bar.service"),)}
    )
    plan = build_plan(
        QuadletIndex.load(tmp_path, ("foo",)),
        [
            RsyncChange().itemize("foo/baz.container", deletion=True),
            RsyncChange().itemize("foo/foo.container", deletion=True),
            RsyncChange().itemize("foo/bar.container", deletion=True),
        ],
    )
    assert plan.remove == ["baz.service", "bar.service", "foo.service"]


def test_remove_multiple_units_with_cycling_dependency(tmp_path: Path):
    """On cycling dependency defaults to alphabetical sorting."""
    quadlet(tmp_path / "foo" / "a.container", {"Unit": (("Requires", "b.service"),)})
    quadlet(tmp_path / "foo" / "b.container", {"Unit": (("Requires", "a.service"),)})
    quadlet(tmp_path / "foo" / "c.container", {"Unit": (("Requires", "b.service"),)})
    plan = build_plan(
        QuadletIndex.load(tmp_path, ("foo",)),
        [
            RsyncChange().itemize("foo/a.container", deletion=True),
            RsyncChange().itemize("foo/c.container", deletion=True),
            RsyncChange().itemize("foo/b.container", deletion=True),
        ],
    )
    assert plan.remove == ["a.service", "b.service", "c.service"]
