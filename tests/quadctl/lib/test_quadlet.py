from pathlib import Path

import pytest

from quadctl.lib.quadlet import BUILTIN_NETWORKS, Quadlet, QuadletIndex
from tests.quadctl.lib.helpers import quadlet


def fake_quadlet(name: str) -> Quadlet:
    p = Path("/tmp") / name
    return Quadlet(p, name)


def test_kind():
    assert fake_quadlet("foo.kube").kind == "kube"


def test_name():
    assert fake_quadlet("foo.kube").name == "foo"


def test_unit():
    assert fake_quadlet("foo.kube").unit == "foo.service"


@pytest.mark.parametrize("utype", ("volume", "network", "image", "pod"))
def test_unit_suffix(utype: str):
    assert fake_quadlet(f"foo.{utype}").unit == f"foo-{utype}.service"


def test_resolve_unit_prerequisits(tmp_path: Path):
    assert quadlet(
        tmp_path / "foo.container",
        {
            "Unit": (
                ("Requires", "bar.service"),
                ("Wants", "baz.service"),
                ("Requisite", "buz.service"),
                ("BindsTo", "buzz.service"),
                ("PartOf", "foobar.service"),
                ("Upholds", "fiz.service"),
            ),
        },
    ).requires == {
        "bar.service",
        "baz.service",
        "buz.service",
        "buzz.service",
        "foobar.service",
        "fiz.service",
    }


def test_resolve_unit_volume_dependencies(tmp_path: Path):
    assert quadlet(
        tmp_path / "foo.container",
        {
            "Container": (
                ("Volume", "/mnt/host:/shared"),
                ("Volume", "data.volume:/data"),
            )
        },
    ).requires == {"data-volume.service"}


@pytest.mark.parametrize("network", BUILTIN_NETWORKS)
def test_resolve_unit_network_depndencies_ignore_builtin(tmp_path: Path, network):
    assert (
        quadlet(
            tmp_path / "foo.container",
            {"Container": (("Network", network),)},
        ).requires
        == set()
    )


def test_resolve_unit_network_dependencies(tmp_path: Path):
    assert quadlet(
        tmp_path / "foo.container", {"Container": (("Network", "public.network"),)}
    ).requires == {"public-network.service"}


def test_resolve_unit_container_depdnencies(tmp_path: Path):
    # not sure about this one
    assert quadlet(
        tmp_path / "foo.container", {"Container": (("Network", "bar.container"),)}
    ).requires == {"bar.service"}


def test_resolve_mount_dependencies(tmp_path: Path):
    # unlike Volume=foo.service, this describes host mounts,
    # when mounted file changes - service should be reloaded.
    assert quadlet(
        tmp_path / "foo.container", {"Container": (("Volume", "./etc:/etc"),)}
    ).mounts == ("etc",)


def test_resolve_mount_dependencies_one_level_up(tmp_path: Path):
    assert quadlet(
        tmp_path / "foo.container", {"Container": (("Volume", "../etc:/etc"),)}
    ).mounts == ("../etc",)


def test_resolve_mounts_ignores_non_container_quadlets(tmp_path: Path):
    assert (
        quadlet(
            tmp_path / "foo.image", {"Container": (("Volume", "./etc:/etc"),)}
        ).mounts
        == ()
    )


def test_index_search_by_unit(tmp_path: Path):
    foo = quadlet(tmp_path / "foo.container", {"Unit": (("Requires", "bar.service"),)})
    bar = quadlet(
        tmp_path / "bar.container", {"Container": (("Volume", "baz.volume:/baz"),)}
    )
    index = QuadletIndex.load(tmp_path)
    found = index.by_unit("foo.service")
    assert found == foo
    assert found != bar


def test_index_search_by_relpath(tmp_path: Path):
    (tmp_path / "foo").mkdir()
    foo = quadlet(tmp_path / "foo" / "foo.container")
    index = QuadletIndex.load(tmp_path / "foo")
    assert index.by_relpath("foo.container") == foo


def test_index_all_units(tmp_path: Path):
    quadlet(tmp_path / "foo.container")
    quadlet(tmp_path / "bar.volume")
    index = QuadletIndex.load(tmp_path)
    assert index.all_units == {"foo.service", "bar-volume.service"}


def test_index_enabled_quadlet_sets(tmp_path: Path):
    quadlet(tmp_path / "foo" / "foo.container")
    quadlet(tmp_path / "foo" / "foo-data.volume")
    quadlet(tmp_path / "bar" / "bar.container")
    quadlet(tmp_path / "bar" / "bar-data.volume")
    quadlet(tmp_path / "public.network")
    index = QuadletIndex.load(tmp_path, ("foo",))
    assert len(index.enabled_quadlets) == 3


def test_index_unit_dependence(tmp_path: Path):
    quadlet(
        tmp_path / "foo" / "foo.container",
        {
            "Unit": (("Requires", "bar.service"),),
        },
    )
    quadlet(tmp_path / "bar" / "bar.container")
    index = QuadletIndex.load(tmp_path, ("foo", "bar"))
    assert index.dependents("bar.service") == {"foo.service"}
