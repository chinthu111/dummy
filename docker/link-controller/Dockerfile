# syntax=docker/dockerfile:1
#
# sodens/link-controller — NetSim:Link node running link_controller from
# components/link_controller.
#
# Build context: local-setup/   (make build-link-controller)
#
ARG DEPS_IMAGE=sodens/deps:local

# ---------------------------------------------------------------- build ----
FROM ${DEPS_IMAGE} AS build

COPY components/link_controller /src/link_controller
# Sources may come from a Windows/OneDrive checkout: normalise line endings.
RUN find /src/link_controller -type f -exec sed -i 's/\r$//' {} +

# link_controller links "served" and "dlep" by plain name and includes
# <DlepInit.h>/<served/served.hpp> without extra include dirs, so expose the
# deps prefix through the standard compiler search variables.
ENV CPLUS_INCLUDE_PATH=/opt/deps/include \
    LIBRARY_PATH=/opt/deps/lib \
    LD_LIBRARY_PATH=/opt/deps/lib

# CMAKE_INSTALL_PREFIX=/usr makes the DLEP config land in
# /usr/etc/netsim/link_controller/dlep, the path hard-coded in main.cpp.
RUN cmake -S /src/link_controller -B /src/build \
          -DCMAKE_BUILD_TYPE=Release \
          -DCMAKE_INSTALL_PREFIX=/usr \
          -DCMAKE_PREFIX_PATH=/opt/deps \
    && cmake --build /src/build -j"$(nproc)" \
    && DESTDIR=/stage cmake --install /src/build

# -------------------------------------------------------------- runtime ----
FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        libboost-system1.74.0 libboost-thread1.74.0 libboost-program-options1.74.0 \
        libboost-log1.74.0 libboost-filesystem1.74.0 libboost-regex1.74.0 \
        libboost-chrono1.74.0 libboost-atomic1.74.0 libboost-date-time1.74.0 \
        libxml2 libprotobuf23 libcurl4 libssl3 libreadline8 \
        iproute2 ebtables iptables iputils-ping ethtool tcpdump curl procps \
        ca-certificates kmod bash \
    && rm -rf /var/lib/apt/lists/* \
    # link_controller calls /sbin/ebtables; use the legacy backend, which
    # matches the ebtables kernel modules loaded on the host.
    && (update-alternatives --set ebtables /usr/sbin/ebtables-legacy || true)

COPY --from=build /opt/deps/lib/ /usr/local/lib/
COPY --from=build /stage/usr/ /usr/
RUN ldconfig \
    && if ldd /usr/bin/link_controller | grep -q 'not found'; then \
         ldd /usr/bin/link_controller; echo 'missing shared libraries' >&2; exit 1; \
       fi \
    && /usr/bin/link_controller --version

COPY docker/link-controller/entrypoint.sh /usr/local/bin/sodens-entrypoint.sh
COPY docker/common/iface-map.sh /usr/local/lib/sodens/iface-map.sh
RUN sed -i 's/\r$//' /usr/local/bin/sodens-entrypoint.sh /usr/local/lib/sodens/iface-map.sh \
    && chmod +x /usr/local/bin/sodens-entrypoint.sh

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/sodens-entrypoint.sh"]
