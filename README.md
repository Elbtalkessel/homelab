# Ansible-driven Quadlet deployment

Homelab provisioning of Podman Quadlets on Fedora CoreOS using Ansible.

## Overview

This repository manages the configuration and deployment of containerized services on a remote host.
Most of the logic lives in `ansible/roles/`; supporting tooling (CoreOS ignition, rendering scripts) sits at the top level.

## Repository layout

| Path                        | Purpose                                                                |
| --------------------------- | ---------------------------------------------------------------------- |
| `ansible/roles/core/`       | Remote host base configuration                                         |
| `ansible/roles/quadlet/`    | Main role: Quadlet sets deployed to the host                           |
| `ansible/roles/sablier/`    | On-demand container suspension; a dependency of `quadlet/traefik`      |
| `ansible/roles/tailscale/`  | Tailscale integration                                                  |
| `ansible/roles/wakeup/`     | Wake-on-LAN for another host                                           |
| `ansible/roles/networking/` | Currently unused                                                       |
| `ansible/scripts/render.py` | Bulk local template rendering                                          |
| `butane/`                   | CoreOS ignition provisioning (mostly abandoned, see [Butane](#butane)) |
| `src`                       | Python packages for extending Ansible functionality                    |

## Playbooks

Playbooks are split in two:

- `ansible/system.yaml` — run as root
- `ansible/user.yaml` — run as the regular user

### Deploying containers

Tasks tagged with `containers` push new Quadlets, trigger a systemd daemon reload, and start any newly added services:

```bash
# from the repository root
ansible-playbook ansible/user.yaml -t containers
# dry-run first
ansible-playbook ansible/user.yaml -t containers --check --diff
```

## Quadlets (`ansible/roles/quadlet`)

`defaults/` defines the list of Quadlet sets to deploy.
A **Quadlet set** is a directory containing a fully working application and everything it depends on - databases, queues, volumes, and so on.

To add a new application, create a directory under `templates/`, preferably named after the main application's service name.
For example, `immich/` must contain `immich.container`, and every related service should start with the `immich` keyword.

### Proxy server

To route traffic through the proxy, enable the `traefik` and `step-ca` Quadlet sets in `defaults/`.

Then add a `traefik.yaml` inside the Quadlet set's template directory. Using `immich` as an example:

```yaml
http:
  services:
    immich:
      loadBalancer:
        servers:
          - url: http://immich:2283
  routers:
    immich:
      rule: "Host(`photos.x.home.arpa`)"
      service: immich
```

If the `sablier` service is deployed on the host, you can use it to suspend idle services.
Include the shared Jinja macro and register the middleware on the router:

```jinja
[%- from '_sablier.yaml.j2' import sablier_middleware -%]
http:
  middlewares:
[[ sablier_middleware("immich") | indent(4, true) ]]
  services:
    immich:
      loadBalancer:
        servers:
          - url: http://immich:2283
  routers:
    immich:
      rule: "Host(`photos.x.home.arpa`)"
      service: immich
      middlewares:
        - immich-sablier@file
```

> **Note:** square brackets `[[ ]]` are used instead of curly braces `{{ }}` so the templates don't conflict with Traefik's Go templating.

### Rendering

Because the number of templates to render is large, rendering them one-by-one with Ansible's `template` task and loops is not feasible.
Instead, templates are rendered in bulk by `ansible/scripts/render.py`, entirely locally - which also speeds up the playbook run considerably.

### Validation

Before template rendering, a Python script checks that all `Requires=`, `Volume=`, and `Network=` dependencies are met; if not, the Ansible playbook fails.
This prevents accidentally removing a service from the deploy list in `defaults/` while something still depends on it - but don't rely on it as a guarantee.

## Butane

Largely abandoned. There is an example at `butane/default.yaml` and `bin/igniter`, which sets up a server,
renders the Butane file into an ignition file, and serves its content.
During installation, run `bin/auto-ignite` in a second window with the CoreOS machine's IP as the only argument, and the installation will start.

## Development

Quality gates (type check, lint, format check, tests) run as pre-commit hooks inside `devenv shell`; the commands are defined in `devenv.nix`.
