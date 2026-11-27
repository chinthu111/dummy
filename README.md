# ---- stage 1: build MeshGraphViewer (compiler only here) ----
FROM ubuntu:22.04 AS build
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential xxd libmicrohttpd-dev git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt
RUN git clone https://github.com/mwarning/MeshGraphViewer.git \
 && make -C MeshGraphViewer \
 && git clone https://github.com/mwarning/meshnet-lab.git

# ---- stage 2: small runtime image ----
FROM ubuntu:22.04
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 iproute2 iputils-ping procps libmicrohttpd12 babeld batctl kmod \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /opt/MeshGraphViewer /opt/MeshGraphViewer
COPY --from=build /opt/meshnet-lab     /opt/meshnet-lab
WORKDIR /opt/meshnet-lab
CMD ["sleep", "infinity"]
