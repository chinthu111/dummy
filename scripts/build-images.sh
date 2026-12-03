#!/bin/bash
# Build all SODENS images with plain `docker build` (no make, no containerlab).
# Run from anywhere; the build context is always local-setup/.
#
#   bash scripts/build-images.sh                 # all images
#   bash scripts/build-images.sh runner plexos   # only these (deps must already exist)
#   SODENS_TAG=v1 bash scripts/build-images.sh   # tag other than "local"
#   SODENS_BUILD_NETWORK=default bash scripts/build-images.sh   # don't use --network=host
#
# Proxy: http_proxy / https_proxy / no_proxy from the environment are passed to
# the builds automatically (only when set). Builds use --network=host by default.
#
# Images: sodens/deps (C++ third-party libs, slow ~15 min, needed only for building),
#         sodens/link-controller, sodens/plexos, sodens/runner, sodens/commander, sodens/air
# Also pulls the third-party runtime images used by docker-compose.yml.
set -euo pipefail

cd "$(dirname "$0")/.."
TAG="${SODENS_TAG:-local}"
ALL=(deps link-controller plexos runner commander air)
IMAGES=("$@")
[ ${#IMAGES[@]} -gt 0 ] || IMAGES=("${ALL[@]}")

proxy_args=()
for v in http_proxy https_proxy no_proxy HTTP_PROXY HTTPS_PROXY NO_PROXY; do
    [ -n "${!v:-}" ] && proxy_args+=(--build-arg "${v}")
done

# Build-time network for RUN steps (apt-get etc.). Default "host" so a proxy on
# localhost / the VM's own resolver is reachable. Set SODENS_BUILD_NETWORK=default
# to use Docker's normal bridge network instead.
BUILD_NETWORK="${SODENS_BUILD_NETWORK:-host}"
proxy_args+=(--network="${BUILD_NETWORK}")

export DOCKER_BUILDKIT=1
for img in "${IMAGES[@]}"; do
    echo "==> building sodens/${img}:${TAG}"
    if [ "${img}" = deps ]; then
        # deps copies nothing in, so its context is just its own folder
        docker build "${proxy_args[@]}" -f docker/deps/Dockerfile -t "sodens/deps:${TAG}" docker/deps
    else
        docker build "${proxy_args[@]}" --build-arg "DEPS_IMAGE=sodens/deps:${TAG}" \
            -f "docker/${img}/Dockerfile" -t "sodens/${img}:${TAG}" .
    fi
done

if [ $# -eq 0 ]; then
    echo "==> pulling third-party images used by docker-compose.yml"
    docker pull influxdb:1.8
    docker pull grafana/grafana:10.4.2
fi

echo
docker images --format '{{.Repository}}:{{.Tag}}\t{{.Size}}' | grep -E '^(sodens/|influxdb:1.8|grafana/grafana:10.4.2)' || true
echo "done. start the lab with: docker compose up -d"
