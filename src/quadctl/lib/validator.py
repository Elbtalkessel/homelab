from quadctl.lib.quadlet import QuadletIndex

# Unit-name suffixes that only the quadlet generator produces. An explicit
# ``Requires=foo-volume.service`` still names a quadlet even if that ``.volume``
# file no longer exists on disk, so a missing volume/network is not silently
# treated as an out-of-scope external unit.
QUADLET_UNIT_SUFFIXES = (
    "-volume.service",
    "-network.service",
    "-image.service",
    "-pod.service",
)


def validate(index: QuadletIndex) -> list[str]:
    """Return violations: enabled units depending on a non-enabled quadlet.

    A dependency counts as a quadlet reference when it names a unit present in
    the library (``.container``/``.kube`` -> bare ``.service``) or when it
    carries a quadlet-only suffix (``-volume.service``, ``-network.service``,
    …). Anything else — ``podman.socket``, ``network-online.target`` — is an
    external unit we cannot verify and is ignored.
    """
    enabled_units = {q.unit for q in index.enabled_quadlets}
    all_units = index.all_units
    violations: list[str] = []
    for quadlet in index.enabled_quadlets:
        for dep in sorted(quadlet.requires):
            if dep in enabled_units:
                continue
            if dep in all_units or dep.endswith(QUADLET_UNIT_SUFFIXES):
                violations.append(f"{quadlet.unit} requires {dep} which is not enabled")
    return violations
