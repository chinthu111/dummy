# SODENS local integration lab

End-to-end test environment for the SODENS components, built with **containerlab** on
**Docker** inside **WSL2** (Ubuntu 24.04) or a Kubuntu VirtualBox VM.

This folder is self-contained: the component sources live in [components/](components/)
and every image is built from them, with `local-setup/` as the Docker build context.
The fixes the lab needed are made directly in those sources (see
[Source fixes](#source-fixes)).

## Topology

```
                         mgmt network 10.10.0.0/24 (eth0 on every node)
   runner .2   influxdb .3   commander .10   plexosA .11   plexosB .12   linkA .21   linkB .22   air .30

   plexosA ──eth1──eth1── linkA[br0] ──eth2──eth1── air[br-air] ──eth2──eth2── [br0]linkB ──eth1──eth1── plexosB
   192.168.100.1          link_controller          shared radio segment         link_controller          192.168.100.2
   02:00:00:00:01:01      tc on eth2, ebtables                                  tc on eth2, ebtables     02:00:00:00:01:02
```

| Node | Image | Role |
|---|---|---|
| `runner` | `sodens/runner` (Python 3.12) | NetSim runner API `:5000/api/v1_0` |
| `linkA`, `linkB` | `sodens/link-controller` | `link_controller` `:8080/api/1.5.2` |
| `plexosA`, `plexosB` | `sodens/plexos` | traffic endpoints, LL-DLEP router, Nomad (optional) |
| `air` | `sodens/air` | Linux bridge joining all link nodes' `eth2` |
| `commander` | `sodens/commander` (Python 3.12) | `scenario_commander`, `link_behaviour_model`, DIS sender |
| `influxdb` | `influxdb:1.8` | link monitoring database `link_monitoring_db` |

The IPs and MACs in [topology/sodens.clab.yml](topology/sodens.clab.yml) and
[config/topology.json](config/topology.json) must stay in sync.

## Folder layout

```
local-setup/
├── Makefile                       all entry points (make help)
├── .dockerignore                  build context = local-setup/ for every image
├── components/                    application source code, one folder per component
│   ├── link_controller/           C++ / CMake (include/, src/, resources/dlep/)
│   ├── runner/                    Python package runner/ + schemas/ + requirements.txt
│   ├── scenario_commander/        Python, scenarioCommander.py + requirements.txt
│   └── link_behaviour_model/      Python, main.py + config/config.yml + requirements.txt
├── docker/                        one folder per image: Dockerfile + its runtime files
│   ├── deps/                      third-party C++ libs (LL-DLEP, served, cpr, influxdb-cxx)
│   ├── link-controller/           Dockerfile, entrypoint.sh (br0, ebtables defaults)
│   ├── runner/                    Dockerfile
│   ├── commander/                 Dockerfile (scenario_commander + link_behaviour_model)
│   ├── plexos/                    Dockerfile, entrypoint.sh, dlep-router.xml, run_tool.sh
│   └── air/                       Dockerfile, entrypoint.sh
├── config/                        lab data: topology.json + run books, Nomad template
├── topology/sodens.clab.yml       containerlab topology
├── tools/dis_sender.py            DIS EntityState generator for link_behaviour_model
├── scripts/                       setup, load topology, link commands, smoke test, log collection
└── tests/                         pytest end-to-end suite
```

Naming: source folders use the component's Python/C++ name (`snake_case`); image folders
under `docker/` use the image name (`kebab-case`, `sodens/<name>:local`).

## 1. One-time setup (WSL2)

Containerlab must run next to the Docker engine it controls, so it can't use Docker
Desktop's engine. Install Docker Engine inside the Ubuntu distro:

1. Docker Desktop → Settings → Resources → WSL integration → turn it **off** for `Ubuntu-24.04`
   (or quit Docker Desktop).
2. Recommended: enable systemd in WSL (`/etc/wsl.conf` → `[boot]` `systemd=true`, then `wsl --shutdown`).
3. In the Ubuntu shell:

```bash
cd /mnt/c/Users/chint/OneDrive/Desktop/SODENS/local-setup
sudo bash scripts/setup-wsl.sh      # docker-ce, containerlab, make, jq, kernel modules
newgrp docker
```

Building from `/mnt/c` works but is slower than building from the Linux filesystem. For
faster builds, clone or copy the repository to `~/sodens` and run from `~/sodens/local-setup`.

## 2. Build, deploy, test

```bash
make build      # first run: ~15-30 min (LL-DLEP, served, cpr, influxdb-cxx are compiled once)
make deploy     # containerlab deploy (asks for sudo)
make load       # POST config/topology.json to the runner, wait for READY
make smoke      # quick health check, incl. link up -> ping -> link down
make test       # pytest end-to-end suite
make destroy
```

After changing sources under `components/`, rebuild only the affected image
(`link_controller` → `make build-link-controller`, `runner` → `make build-runner`,
`scenario_commander` / `link_behaviour_model` → `make build-commander`), then run `make redeploy`.

### Test phases

| Phase | What is checked | How |
|---|---|---|
| 1 link_controller | API `/ping` `/state`, `br0`, htb root qdisc on `eth2`, ebtables policy DROP | `tests/test_01_link_controller.py` |
| 2 runner | topology load, all nodes ACTIVE, links known | `tests/test_02_runner.py` |
| 3+4 commands + data plane | linkUp/Update/Down → ebtables/tc → ping RTT and loss | `tests/test_03_link_commands.py` |
| 4+6 bandwidth + monitoring | iperf3 throughput vs. configured bandwidth, `data_rate` points in InfluxDB | `tests/test_04_bandwidth_monitoring.py` |
| 5 DLEP | DLEP peer session and destinations | `SODENS_DLEP=1 make redeploy && make test-dlep` |
| 7 scenario_commander | link run book executed via runner | `make scenario` |
| 8 traffic (optional) | Nomad jobs from traffic run book | `SODENS_NOMAD=1 make redeploy`, `make scenario-traffic` |
| 9 link_behaviour_model | DIS positions → linkUp/linkUpdate/linkDown | `make lbm` and, in a second shell, `make dis` |

### Manual control

```bash
bash scripts/link-cmd.sh up 50000 5000000   # both directions up: 50 ms, 5 Mbit/s
bash scripts/link-cmd.sh update 10000       # change latency to 10 ms
bash scripts/link-cmd.sh down
bash scripts/link-cmd.sh state              # runner state as JSON
make shell-linkA                             # tc -s qdisc show dev eth2 ; ebtables -L --Lc
docker exec -it clab-sodens-air tcpdump -ni br-air
make collect                                 # logs + tc/ebtables/runner/influx state → artifacts/
```

## 3. Alternative: deploy with docker compose (no make, no containerlab)

Same nodes, IPs and MACs as the containerlab lab, plus **Grafana**, and with all
inputs **mounted from the host** instead of baked into the images.

```bash
bash scripts/build-images.sh        # build all images once (plain docker build; ~15-30 min first time)
bash scripts/kernel-modules.sh      # host kernel modules (once per boot)
docker compose up -d                # start everything
make smoke                          # optional: same checks as before (scripts detect compose names)
docker compose down                 # stop (add -v to also wipe InfluxDB + Grafana data)
```

| What | Where |
|---|---|
| Topology | `config/topology.json`, **auto-loaded** into the runner by the `runner-agent` service (also after a runner restart) |
| Run books, Nomad template | `config/inputFiles/` (mounted into the commander) |
| link_behaviour_model settings | `config/link_behaviour_model/config.yml` (mounted, `LBM_CONFIG`) |
| Link monitoring dashboard | **http://localhost:3000** (Grafana, anonymous viewer; `admin`/`admin` to edit) |
| Raw monitoring data | InfluxDB `10.10.0.3:8086`, database `link_monitoring_db` |

Edit inputs on the host, then apply them:
- run books / link model config: picked up on the next `make scenario` / `make lbm` (no restart needed)
- topology: `docker compose restart runner` (the agent reloads it automatically)

InfluxDB measurements shown in Grafana:
- `data_rate`: measured traffic per flow, written by link_controller (`number_bytes` = bytes/s, `number_packets` = packets/s, `data_rate_limit`)
- `link_state`: runner's configured link state per direction (`up`, `bandwidth`, `latency` µs, `jitter`, `loss`, `corruption`), written by `runner-agent` every 5 s
- `node_state`: runner's node reachability (`active`)

How the wiring works: each containerlab veth cable becomes a two-member Docker
bridge network (`sodens-cable-a/b`, `sodens-air-a/b`, subnets `172.30.x.0/29`).
Docker doesn't fix interface names, so the entrypoints rename interfaces by subnet
(`IFACE_MAP`, [docker/common/iface-map.sh](docker/common/iface-map.sh)) to keep
`eth0` = mgmt and `eth1`/`eth2` = data, and remove the Docker-assigned data IPs.
Under containerlab these variables are unset and nothing changes.

Don't run both deployments at the same time: they use the same `10.10.0.0/24` subnet.
Containers are named `sodens-<node>` (containerlab: `clab-sodens-<node>`); the
scripts, tests and Makefile helpers detect which one is running.

## Toggles

| Variable | Default | Effect |
|---|---|---|
| `SODENS_DLEP` | `0` | `1`: link_controller runs its DLEP modem, and the Plexos nodes run an LL-DLEP router. With `0`, link_controller starts with `-d`. |
| `SODENS_MONITORING` | `1` | link monitoring to InfluxDB |
| `SODENS_NOMAD` | `0` | Nomad dev agent on the Plexos nodes |
| `SODENS_LOG_LEVEL` | `INFO` | link_controller verbosity |

Set them on the command line, e.g. `SODENS_DLEP=1 make redeploy`, or for docker compose
`SODENS_DLEP=1 docker compose up -d` (recreates the affected containers). DLEP is off by default.
With DLEP on, every linkUp fails unless the modem has a DLEP router peer, so turn it on
only after phases 1–4 pass.

## What the lab provides around the code

| Expectation in the code | Provided by |
|---|---|
| `link_controller` config at `/usr/etc/netsim/link_controller/dlep/ll_dlep_config.xml` | build with `CMAKE_INSTALL_PREFIX=/usr` |
| shaping interface literally `eth2`, DLEP on `br0` | containerlab links and the link entrypoint |
| `/sbin/tc`, `/sbin/ebtables`, starting state "all links down" | link image (ebtables-legacy), entrypoint sets FORWARD policy DROP |
| runner schemas in `/etc/netsim/...` | `components/runner/schemas/`, copied there by the runner image (permissive stand-ins) |
| `link_behaviour_model` imports `scenario_commander`; needs a `config.yml` and `opendis` | `SCENARIO_COMMANDER_DIR` / `LBM_CONFIG` set in the commander image; `components/link_behaviour_model/config/config.yml` |
| `scenario_commander` resolves run-book names against `inputFiles/` | commander image copies `config/inputFiles/` there |

## Source fixes

Bugs the lab hit, fixed directly in `components/`:

| Id | File | Problem → fix |
|---|---|---|
| SC-001 | `scenario_commander/control/runTimeControl.py` | passed `all_links_down_cmd=` to `LinkManager`, which only accepts `all_links_down_end` → `KeyError` at start. Now passes `all_links_down_end=`. |
| LBM-001 | `link_behaviour_model/main.py` | with `send_netsim_cmd: true`, `__get_state()` iterated the runner state dict's keys → `TypeError`. Now iterates its `links` list. |
| LBM-002 | `link_behaviour_model/tools.py` | required a copy of `scenario_commander` inside its own folder and `./config/config.yml` in the working directory. Now finds `scenario_commander` via `$SCENARIO_COMMANDER_DIR` or as a sibling folder, and the config via `$LBM_CONFIG` or `config/config.yml` next to `tools.py`. |
| LC-001 | `link_controller/src/link_monitoring.cpp` | parsed `ebtables -L --Lc` lines by fixed token position, so the default rule `-p IPv4 --ip-dst 224.0.0.117 -j DROP` made `std::stoll("bcnt")` throw → link_controller aborted ~5 s after start. Now reads `pcnt`/`bcnt` by name and skips rules that aren't MAC-pair rules. |
| RUN-001 | `runner/runner/simulation_state_monitor.py` | pinged with `ping -c1 -n1`, which iputils rejects, so no node ever became ACTIVE. Now `ping -c1 -n -W1` (the old ping shim is gone). |
| RUN-002 | `runner/runner/simulation_state_monitor.py`, `__main__.py` | used `asyncio` `loop=` arguments removed in Python 3.10, which pinned the runner to Python 3.9. Removed, so the runner image now uses Python 3.12. |

## Troubleshooting

- **`docker: command not found` / Docker Desktop paths**: run `scripts/setup-wsl.sh` and
  disable Docker Desktop's WSL integration.
- **Docker not running after a WSL restart** (no systemd): `sudo service docker start`.
- **link node exits / `tc` or `ebtables` errors**: run `make modules`, then check
  `docker logs clab-sodens-linkA`. The container stays up after a crash (`KEEP_ALIVE=1`)
  so you can inspect it.
- **runner stuck in VALIDATING**: a node's mgmt IP doesn't answer ping. Check
  `docker exec clab-sodens-runner ping -c1 10.10.0.21`.
- **linkUp returns `LINK_MODIFICATION_FAILED`**: check the link_controller log. With
  `SODENS_DLEP=1`, check `/var/log/dlep_router*.log` on the Plexos node and `GET /peers`.
- **ping works while the link is down**: ebtables isn't filtering. Check
  `ebtables -L FORWARD` in the link node, and load `ebtables`/`ebtable_filter` with `make modules`.
