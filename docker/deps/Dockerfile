# syntax=docker/dockerfile:1
#
# sodens/deps — third-party C++ libraries needed by link_controller and the
# Plexos DLEP router, built once and installed under /opt/deps:
#   - LL-DLEP (libdlep + the "Dlep" example binary used as DLEP router)
#   - served (REST server used by link_controller)
#   - cpr + influxdb-cxx v0.7.1 (InfluxDB client used by link monitoring)
#
# Build (from local-setup/):  make build-deps
# No files are copied in, so the build context is just this folder.
#
FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
ARG LLDLEP_REF=master
ARG SERVED_REF=master
ARG CPR_REF=1.9.3
ARG INFLUXDB_CXX_REF=v0.7.1

ENV PREFIX=/opt/deps

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake git ca-certificates pkg-config \
        libboost-all-dev libxml2-dev libxml2-utils \
        libprotobuf-dev protobuf-compiler libreadline-dev \
        libcurl4-openssl-dev libssl-dev nlohmann-json3-dev ragel \
        doxygen graphviz \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src

# ---- LL-DLEP ---------------------------------------------------------------
# WARNINGS_AS_ERRORS defaults to ON upstream; GCC 11 emits warnings LL-DLEP
# was not written for, so turn it off. Tests are always built upstream, so we
# build everything (needs Boost.Test, included in libboost-all-dev).
RUN git clone https://github.com/mit-ll/LL-DLEP.git lldlep \
    && cd lldlep && git checkout "${LLDLEP_REF}" \
    && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
             -DCMAKE_INSTALL_PREFIX="${PREFIX}" -DWARNINGS_AS_ERRORS=OFF \
    && cmake --build build -j"$(nproc)" \
    && cmake --install build \
    && mkdir -p "${PREFIX}/share/lldlep" \
    && cp -r config "${PREFIX}/share/lldlep/"

# ---- served ----------------------------------------------------------------
RUN git clone https://github.com/meltwater/served.git served \
    && cd served && git checkout "${SERVED_REF}" \
    && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
             -DCMAKE_INSTALL_PREFIX="${PREFIX}" \
             -DSERVED_BUILD_TESTS=OFF -DSERVED_BUILD_EXAMPLES=OFF \
    && cmake --build build -j"$(nproc)" \
    && cmake --install build

# ---- cpr (required by influxdb-cxx >= 0.7) ----------------------------------
RUN git clone --depth 1 --branch "${CPR_REF}" https://github.com/libcpr/cpr.git cpr \
    && cmake -S cpr -B cpr/build -DCMAKE_BUILD_TYPE=Release \
             -DCMAKE_INSTALL_PREFIX="${PREFIX}" -DBUILD_SHARED_LIBS=ON \
             -DCPR_USE_SYSTEM_CURL=ON -DCPR_FORCE_USE_SYSTEM_CURL=ON \
             -DCPR_BUILD_TESTS=OFF -DCPR_ENABLE_SSL=ON \
    && cmake --build cpr/build -j"$(nproc)" \
    && cmake --install cpr/build

# ---- influxdb-cxx -----------------------------------------------------------
# Upstream always adds -Werror/-pedantic-errors when built standalone; strip
# them so GCC 11 warnings do not fail the third-party build.
RUN git clone --depth 1 --branch "${INFLUXDB_CXX_REF}" https://github.com/offa/influxdb-cxx.git influxdb-cxx \
    && sed -i 's/-pedantic-errors//g; s/-Werror//g' influxdb-cxx/CMakeLists.txt \
    && cmake -S influxdb-cxx -B influxdb-cxx/build -DCMAKE_BUILD_TYPE=Release \
             -DCMAKE_INSTALL_PREFIX="${PREFIX}" -DCMAKE_PREFIX_PATH="${PREFIX}" \
             -DINFLUXCXX_TESTING=OFF -DINFLUXCXX_SYSTEMTEST=OFF \
    && cmake --build influxdb-cxx/build -j"$(nproc)" \
    && cmake --install influxdb-cxx/build

# Make the install tree self-describing for the images that copy from it.
RUN ls -la "${PREFIX}/lib" "${PREFIX}/bin" "${PREFIX}/include" > "${PREFIX}/MANIFEST.txt"
