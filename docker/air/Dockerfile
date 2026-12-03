# syntax=docker/dockerfile:1
#
# sodens/air — the shared "radio" segment. A plain Linux bridge inside a
# container that every NetSim:Link node's eth2 plugs into. Keeping it in a
# container (instead of a bridge on the WSL/VM host) avoids host sysctl and
# Docker iptables interference and lets you tcpdump the air from one place.
#
# Build context: local-setup/   (make build-air)
#
FROM alpine:3.20

RUN apk add --no-cache bash iproute2 tcpdump ethtool

COPY docker/air/entrypoint.sh /usr/local/bin/sodens-entrypoint.sh
COPY docker/common/iface-map.sh /usr/local/lib/sodens/iface-map.sh
RUN sed -i 's/\r$//' /usr/local/bin/sodens-entrypoint.sh /usr/local/lib/sodens/iface-map.sh \
    && chmod +x /usr/local/bin/sodens-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/sodens-entrypoint.sh"]
