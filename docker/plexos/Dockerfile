# syntax=docker/dockerfile:1
#
# sodens/plexos — simulated Plexos (mission) node:
#   - data interface eth1 towards its NetSim:Link node
#   - optional LL-DLEP router (talks DLEP to link_controller's modem side)
#   - iperf2/iperf3/fping for traffic tests
#   - optional Nomad dev agent (target of scenario_commander traffic jobs)
#
# Build context: local-setup/   (make build-plexos)
#
ARG DEPS_IMAGE=sodens/deps:local
FROM ${DEPS_IMAGE} AS deps

FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
ARG INSTALL_NOMAD=true
ARG NOMAD_VERSION=1.7.7

RUN apt-get update && apt-get install -y --no-install-recommends \
        libboost-system1.74.0 libboost-thread1.74.0 libboost-program-options1.74.0 \
        libxml2 libprotobuf23 libreadline8 \
        iproute2 iputils-ping ethtool tcpdump iperf iperf3 fping curl unzip \
        ca-certificates procps bash \
    && rm -rf /var/lib/apt/lists/*

# LL-DLEP library + example binary (used in router mode)
COPY --from=deps /opt/deps/lib/ /usr/local/lib/
COPY --from=deps /opt/deps/bin/Dlep /usr/local/bin/Dlep
RUN ldconfig && if ldd /usr/local/bin/Dlep | grep -q 'not found'; then ldd /usr/local/bin/Dlep; exit 1; fi

# Same DLEP protocol definition the link_controller (modem side) uses.
COPY components/link_controller/resources/dlep/protocol/ /etc/sodens/dlep/protocol/
COPY docker/plexos/dlep-router.xml /etc/sodens/dlep/dlep-router.xml

RUN if [ "${INSTALL_NOMAD}" = "true" ]; then \
        curl -fsSL -o /tmp/nomad.zip \
          "https://releases.hashicorp.com/nomad/${NOMAD_VERSION}/nomad_${NOMAD_VERSION}_linux_amd64.zip" \
        && unzip /tmp/nomad.zip -d /usr/local/bin && rm /tmp/nomad.zip \
        && nomad version; \
    fi

COPY docker/plexos/entrypoint.sh /usr/local/bin/sodens-entrypoint.sh
COPY docker/plexos/run_tool.sh /opt/sodens/run_tool.sh
COPY docker/common/iface-map.sh /usr/local/lib/sodens/iface-map.sh
RUN sed -i 's/\r$//' /usr/local/bin/sodens-entrypoint.sh /opt/sodens/run_tool.sh /etc/sodens/dlep/*.xml \
        /usr/local/lib/sodens/iface-map.sh \
    && chmod +x /usr/local/bin/sodens-entrypoint.sh /opt/sodens/run_tool.sh \
    && mkdir -p /var/log/traffic_flows

ENTRYPOINT ["/usr/local/bin/sodens-entrypoint.sh"]
