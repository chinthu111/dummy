# SODENS local integration lab (containerlab + Docker) — run from local-setup/
#
#   make help        list targets
#   make setup       one-time: docker-ce, containerlab, kernel modules (sudo)
#   make build       build all images
#   make deploy      start the lab            make destroy   stop it
#   make load        load topology into runner
#   make smoke       quick health check       make test      pytest e2e suite
#
# Toggles (also passed to containerlab):  SODENS_DLEP=1  SODENS_NOMAD=1  SODENS_MONITORING=0

SHELL        := /bin/bash
.DEFAULT_GOAL := help

TAG          ?= local
DOCKER       ?= docker
CLAB         ?= sudo -E containerlab
TOPO         := topology/sodens.clab.yml
# container name prefix: "sodens-" when deployed with docker compose, else containerlab's
PREFIX       ?= $(shell docker inspect sodens-runner >/dev/null 2>&1 && echo sodens- || echo clab-sodens-)
VENV         ?= $(HOME)/.venvs/sodens-local-setup
BUILD_ARGS   ?=
# images built from docker/<name>/Dockerfile with local-setup/ as context
IMAGES       := link-controller plexos runner commander air

export SODENS_DLEP       ?= 0
export SODENS_NOMAD      ?= 0
export SODENS_MONITORING ?= 1
export SODENS_LOG_LEVEL  ?= INFO
export DOCKER_BUILDKIT   := 1

.PHONY: help setup modules build build-deps build-link-controller build-runner build-plexos \
        build-commander build-air deploy destroy redeploy status load smoke test test-dlep \
        test-venv scenario scenario-traffic lbm dis logs collect shell-% fix-eol clean

help: ## show this help
	@grep -hE '^[a-zA-Z_%-]+:.*?## ' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

# ------------------------------------------------------------------ setup ----
setup: fix-eol ## one-time host setup: docker-ce, containerlab, kernel modules (uses sudo)
	sudo bash scripts/setup-wsl.sh

modules: ## load kernel modules (bridge, ebtables, htb, netem, u32) on the host
	@bash scripts/kernel-modules.sh

fix-eol: ## strip Windows CRLF line endings from local-setup scripts/configs
	@find . -type f \( -name '*.sh' -o -name '*.py' -o -name '*.yml' -o -name '*.json' \
	   -o -name '*.csv' -o -name '*.xml' -o -name 'Makefile' -o -name 'Dockerfile' \) \
	   -not -path './topology/clab-*' -not -path '*/.git/*' -exec sed -i 's/\r$$//' {} +

# ------------------------------------------------------------------ build ----
build: build-deps $(addprefix build-,$(IMAGES)) ## build all images

build-deps: ## C++ deps image: LL-DLEP, served, cpr, influxdb-cxx (slow, ~15 min)
	$(DOCKER) build $(BUILD_ARGS) -f docker/deps/Dockerfile -t sodens/deps:$(TAG) docker/deps

build-link-controller: ## link_controller image (compiles components/link_controller)
build-plexos:          ## simulated Plexos node image (LL-DLEP router, iperf, Nomad)
build-runner:          ## runner image (components/runner)
build-commander:       ## commander image (scenario_commander + link_behaviour_model)
build-air:             ## shared radio segment image

$(addprefix build-,$(IMAGES)): build-%:
	$(DOCKER) build $(BUILD_ARGS) --build-arg DEPS_IMAGE=sodens/deps:$(TAG) \
	  -f docker/$*/Dockerfile -t sodens/$*:$(TAG) .

# ---------------------------------------------------------------- lab ops ----
deploy: modules ## deploy the lab (containerlab)
	$(CLAB) deploy -t $(TOPO) --reconfigure

destroy: ## destroy the lab
	$(CLAB) destroy -t $(TOPO) --cleanup

redeploy: destroy deploy ## destroy + deploy

status: ## show lab nodes
	$(CLAB) inspect -t $(TOPO)

load: ## load config/topology.json into the runner and wait for READY
	@bash scripts/load-topology.sh

smoke: ## quick health check of the deployed lab
	@bash scripts/smoke-test.sh

# ------------------------------------------------------------------ tests ----
$(VENV)/bin/pytest: tests/requirements.txt
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install -q -r tests/requirements.txt
	@touch $@

test-venv: $(VENV)/bin/pytest

test: test-venv ## run the pytest end-to-end suite against the deployed lab
	$(VENV)/bin/pytest -v tests

test-dlep: test-venv ## run the suite including DLEP tests (deploy with SODENS_DLEP=1)
	SODENS_DLEP=1 $(VENV)/bin/pytest -v tests

# -------------------------------------------------------- scenario tools ----
scenario: ## run scenario_commander with the link run book (interactive)
	$(DOCKER) exec -it $(PREFIX)commander bash -lc \
	  'cd /opt/sodens/scenario_commander && python scenarioCommander.py -t /opt/sodens/config/topology.json -rl linkRunBook.csv'

scenario-traffic: ## scenario_commander with link + traffic run books (needs SODENS_NOMAD=1)
	@echo "NOTE: traffic jobs are only sent if SEND_COMMANDS['nomad'] is True in scenarioCommander.py"
	$(DOCKER) exec -it $(PREFIX)commander bash -lc \
	  'cd /opt/sodens/scenario_commander && python scenarioCommander.py -t /opt/sodens/config/topology.json -rl linkRunBook.csv -rt trafficRunBook.csv'

lbm: ## run link_behaviour_model (listens for DIS on UDP 3001); use `make dis` in a 2nd shell
	$(DOCKER) exec -it $(PREFIX)commander bash -lc 'cd /opt/sodens/link_behaviour_model && python main.py'

dis: ## send DIS EntityState PDUs (plexosB moves away and back)
	$(DOCKER) exec -it $(PREFIX)commander python /opt/sodens/tools/dis_sender.py $(DIS_ARGS)

# ------------------------------------------------------------- debugging ----
logs: ## tail docker logs of all lab nodes
	@for n in influxdb runner commander plexosA plexosB linkA linkB air; do \
	  echo "===== $$n ====="; $(DOCKER) logs --tail 30 $(PREFIX)$$n 2>&1; done

collect: ## collect logs, tc/ebtables state, runner state, influx data into artifacts/
	@bash scripts/collect-logs.sh

shell-%: ## open a shell in a node, e.g. make shell-linkA
	$(DOCKER) exec -it $(PREFIX)$* bash || $(DOCKER) exec -it $(PREFIX)$* sh

clean: ## remove local artifacts and the containerlab lab directory
	rm -rf artifacts topology/clab-sodens
