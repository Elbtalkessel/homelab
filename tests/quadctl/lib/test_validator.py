from quadctl.lib.quadlet import QuadletIndex
from quadctl.lib.validator import validate
from tests.quadctl.lib.helpers import quadlet


def test_validate_no_dependencies(tmp_path):
    quadlet(tmp_path / "foo" / "foo.container")
    assert validate(QuadletIndex.load(tmp_path, ("foo",))) == []


def test_validate_enabled_dependency(tmp_path):
    quadlet(
        tmp_path / "foo" / "foo.container", {"Unit": (("Requires", "bar.service"),)}
    )
    quadlet(tmp_path / "bar" / "bar.container")
    assert validate(QuadletIndex.load(tmp_path, ("foo", "bar"))) == []


def test_validate_disabled_volume_dependency(tmp_path):
    """A quadlet in the library that is not enabled is reported."""
    quadlet(
        tmp_path / "foo" / "foo.container",
        {"Container": (("Volume", "data.volume:/data"),)},
    )
    quadlet(tmp_path / "data" / "data.volume")
    assert validate(QuadletIndex.load(tmp_path, ("foo",))) == [
        "foo.service requires data-volume.service which is not enabled"
    ]


def test_validate_disabled_container_dependency(tmp_path):
    """An explicit Requires= on a non-enabled container is reported."""
    quadlet(
        tmp_path / "foo" / "foo.container", {"Unit": (("Requires", "bar.service"),)}
    )
    quadlet(tmp_path / "bar" / "bar.container")
    assert validate(QuadletIndex.load(tmp_path, ("foo",))) == [
        "foo.service requires bar.service which is not enabled"
    ]


def test_validate_missing_quadlet_suffix(tmp_path):
    """A quadlet-only suffix with no file in the library is reported."""
    quadlet(
        tmp_path / "foo" / "foo.container",
        {"Unit": (("Requires", "ghost-network.service"),)},
    )
    assert validate(QuadletIndex.load(tmp_path, ("foo",))) == [
        "foo.service requires ghost-network.service which is not enabled"
    ]


def test_validate_ignores_external_units(tmp_path):
    """External units (podman.socket, targets) are not quadlets."""
    quadlet(
        tmp_path / "foo" / "foo.container",
        {
            "Unit": (
                ("Requires", "podman.socket"),
                ("Wants", "network-online.target"),
            )
        },
    )
    assert validate(QuadletIndex.load(tmp_path, ("foo",))) == []
