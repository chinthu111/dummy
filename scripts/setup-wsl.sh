#!/bin/bash
# One-time preparation of an Ubuntu 22.04/24.04 WSL2 distro (or a Kubuntu VM)
# for the SODENS containerlab lab. Run with sudo:   sudo bash scripts/setup-wsl.sh
#
# Installs: Docker Engine (docker-ce, inside this distro), containerlab, make,
# jq, python3-venv, and loads the kernel modules link_controller needs.
#
# Docker Desktop note: containerlab must manage containers in the same
# network namespaces it runs in. Docker Desktop's engine lives in a separate
# "docker-desktop" distro, so it is NOT supported here. Disable Docker
# Desktop's WSL integration for this distro (Settings > Resources > WSL
# integration) or quit Docker Desktop before running this script.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Run as root: sudo bash $0" >&2
    exit 1
fi
TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || echo root)}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "==> Checking for Docker Desktop integration"
if command -v docker >/dev/null 2>&1 && command -v docker | grep -q '^/mnt/'; then
    echo "WARNING: 'docker' resolves to $(command -v docker) (Docker Desktop)."
    echo "         Disable WSL integration for this distro in Docker Desktop, then re-run."
    echo "         Continuing; docker-ce will be installed to /usr/bin/docker."
fi

if grep -qi microsoft /proc/version 2>/dev/null; then
    if ! grep -qs '^\s*systemd\s*=\s*true' /etc/wsl.conf; then
        echo "NOTE: systemd is not enabled in /etc/wsl.conf. Docker will be started with"
        echo "      'service docker start' (needed after every WSL restart). To enable systemd:"
        echo "      printf '[boot]\nsystemd=true\n' | sudo tee -a /etc/wsl.conf ; wsl --shutdown"
    fi
fi

echo "==> Installing base packages"
apt-get update
apt-get install -y ca-certificates curl gnupg make jq git python3 python3-venv python3-pip \
                   iproute2 iputils-ping kmod

if [ ! -x /usr/bin/docker ]; then
    echo "==> Installing Docker Engine (docker-ce)"
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    # shellcheck disable=SC1091
    . /etc/os-release
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
        > /etc/apt/sources.list.d/docker.list
    apt-get update
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
else
    echo "==> Docker Engine already installed: $(/usr/bin/docker --version)"
fi

echo "==> Starting Docker"
if pidof systemd >/dev/null 2>&1 && systemctl list-units >/dev/null 2>&1; then
    systemctl enable --now docker
else
    service docker start || true
fi

if [ "${TARGET_USER}" != "root" ]; then
    usermod -aG docker "${TARGET_USER}"
    echo "    added ${TARGET_USER} to the docker group (open a new shell to use docker without sudo)"
fi

if ! command -v containerlab >/dev/null 2>&1; then
    echo "==> Installing containerlab"
    bash -c "$(curl -sL https://get.containerlab.dev)"
else
    echo "==> containerlab already installed: $(containerlab version | grep -i version | head -1)"
fi

echo "==> Loading kernel modules"
bash "${SCRIPT_DIR}/kernel-modules.sh"

echo
echo "Done. Next steps (as ${TARGET_USER}, from local-setup/):"
echo "   newgrp docker        # or open a new shell"
echo "   make build           # first build takes 15-30 min (C++ dependencies)"
echo "   make deploy && make load && make smoke"
