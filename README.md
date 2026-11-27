# ---- stage 1: build MeshGraphViewer from the local copy ----
FROM ubuntu:22.04 AS build
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential xxd libmicrohttpd-dev \
    && rm -rf /var/lib/apt/lists/*
COPY MeshGraphViewer /opt/MeshGraphViewer
# clean first: a binary built on the VM itself would be linked against different library versions
RUN (make -C /opt/MeshGraphViewer clean || true) \
 && make -C /opt/MeshGraphViewer

# ---- stage 2: small runtime image ----
FROM ubuntu:22.04
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 iproute2 iputils-ping procps libmicrohttpd12 babeld batctl kmod \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /opt/MeshGraphViewer /opt/MeshGraphViewer
COPY meshnet-lab /opt/meshnet-lab
WORKDIR /opt/meshnet-lab
CMD ["sleep", "infinity"]


RUN sed -i 's/-Werror//g' /opt/MeshGraphViewer/Makefile \
 && (make -C /opt/MeshGraphViewer clean || true) \
 && make -C /opt/MeshGraphViewe
