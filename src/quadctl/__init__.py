"""Plan and validate a Podman Quadlet deployment.

Consumes the ``rsync --itemize-changes`` output emitted by the quadlet
``synchronize`` push and turns it into a restart / start / remove plan that
Ansible executes after ``systemctl --user daemon-reload``. Also validates that
an enabled container set has no dangling dependency on a removed quadlet.

Two input shapes are supported (both subcommands take the same pair):

    # 1. a single JSON object on stdin (what the Ansible role sends)
    printf '%s' '{"library_root": ".../templates/containers",
                  "containers": {"foo": null, "bar": {"suspend": true}},
                  "itemize": ">f+++++++++ foo.container"}' | quadctl plan -

    # 2. paths via flags, bare itemize output on stdin
    printf '>f+++++++++ foo.container' |
        quadctl -c ansible/roles/quadlet/templates/containers \
                -d ansible/roles/quadlet/defaults/main.yaml plan -

``validate`` is the pre-sync check: it reads the enabled set and reports any
enabled quadlet whose dependency (``Requires=``, ``Wants=``, ``Volume=``,
``Network=``, …) points at a quadlet that exists in the library but is not
enabled. References to non-quadlet units (``podman.socket``,
``network-online.target``, …) are out of scope and ignored.
"""

import json
import sys

from quadctl.lib.cli import Action, parse_arguments
from quadctl.lib.planner import build_plan
from quadctl.lib.quadlet import QuadletIndex
from quadctl.lib.validator import validate


def cli() -> int:
    action, request = parse_arguments()
    index = QuadletIndex.load(request.library_root, request.containers)

    if action == Action.PLAN:
        plan = build_plan(index, request.itemize.splitlines())
        print(json.dumps(plan.to_dict(), indent=2))
        return 0

    violations = validate(index)
    print(json.dumps({"violations": violations}, indent=2))
    for v in violations:
        print(v, file=sys.stderr)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(cli())
