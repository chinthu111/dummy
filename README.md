Terms & Definitions
Workload Virtualisation – Interfaces & Standards
1. Virtualization & Hardware Interfaces
Type 1 Hypervisor

A bare-metal virtualization layer installed directly on hardware that abstracts CPU, memory, storage, and networking resources and provides isolated virtual machines.

Hardware Virtualization Extensions (VT-x / AMD-V)

Processor-level features enabling efficient virtualization by allowing the hypervisor to control privileged execution modes and isolate guest operating systems.

VirtIO

A standardized paravirtualized device interface used between a hypervisor and guest operating systems.

Purpose:

Provide efficient virtual network and storage devices.

Avoid hardware emulation overhead.

Typical Devices:

VirtIO-net (virtual NIC)

VirtIO-blk (virtual block device)

Nature: Semi-standard virtualization interface.

Virtual Machine (VM)

An isolated software-defined compute environment created and managed by a hypervisor that hosts a guest operating system.

2. Operating System & Kernel Interfaces
POSIX (Portable Operating System Interface)

A standardized API (IEEE 1003.1) defining system calls and interfaces between user-space applications and the operating system.

Used For:

File operations

Process management

Inter-process communication

Filesystem access

Architectural Role:
Provides the execution contract between:

Node agent

Container runtime

Storage services

Network utilities

Linux Namespaces

Kernel-level isolation mechanism that provides process-level separation of:

PID space

Network interfaces

Mount points

IPC

UTS (hostname)

Architectural Role:
Foundation of container isolation.

cgroups (Control Groups)

Kernel feature used to limit, account, and isolate resource usage (CPU, memory, I/O) of process groups.

Architectural Role:
Ensures deterministic resource allocation per container.

Netlink

A Linux kernel interface used for communication between user-space and kernel networking subsystems.

Used For:

Creating virtual interfaces

Configuring routing tables

Managing bridges and VLANs

Architectural Role:
Used by network plugins to configure virtual networking.

3. Container & Orchestration Standards
OCI (Open Container Initiative)

An industry standard defining specifications for container formats and runtimes.

OCI includes:

OCI Image Specification
Defines how container images are structured (layers, manifest, configuration).

OCI Runtime Specification
Defines how a container runtime must create and execute containers.

OCI Distribution Specification
Defines how container images are distributed via registries over HTTP.

Architectural Role:
Ensures portability and vendor neutrality of containerized workloads.

Container Runtime

A software component responsible for:

Pulling container images

Creating container root filesystems

Setting up namespaces and cgroups

Launching container processes

It must comply with the OCI Runtime Specification.

CRI (Container Runtime Interface)

A standardized interface between an orchestrator data plane and a container runtime.

Protocol:

Typically gRPC-based

Purpose:

Abstract runtime implementation

Enable pluggable container runtimes

Architectural Role:
Southbound interface of orchestrator.

CNI (Container Network Interface)

A specification defining how network plugins configure networking for containers.

Defines:

ADD

DEL

CHECK operations

Used For:

IP allocation

veth creation

Bridge configuration

Overlay networking

Architectural Role:
Decouples orchestrator from networking implementation.

CSI (Container Storage Interface)

A specification that standardizes how container orchestrators provision and manage storage.

Defines:

Volume creation

Volume attachment

Mount operations

Architectural Role:
Abstracts storage backends from workload management.

4. Networking Concepts
Layer 2 (L2) Traffic

Data-link layer communication responsible for frame forwarding within a local broadcast domain.

Examples:

MAC addressing

VLAN segmentation

Architectural Role:
Used inside virtual switches and bridging.

Layer 3 (L3) Traffic

Network-layer communication responsible for routing packets between different networks.

Examples:

IP addressing

Routing tables

Architectural Role:
Used for workload communication beyond local segments.

Virtual Switch (vSwitch)

Software-based switching component that forwards traffic between:

Virtual machines

Containers

Physical NICs

Operates at:

L2 (bridging)

May support L3 routing features

Overlay Network

A logical network built on top of another network infrastructure.

Purpose:

Isolate workload traffic

Enable multi-tenant environments

Decouple physical topology from logical topology

Often implemented via CNI plugins.

5. Registry & Distribution Interfaces
Container Registry

A repository storing container images accessible via the OCI Distribution specification.

Communication:

HTTPS

RESTful API

Functions:

Image storage

Versioning

Digest verification

Authentication

Image Manifest

A metadata document describing:

Image layers

Configuration

Digest values

Defined by OCI Image Specification.

Image Layer

An immutable filesystem layer forming part of a container image.

Layers are:

Content-addressable

SHA-256 hashed

6. Control Plane & Data Plane Concepts
Orchestrator Control Plane

Logical component responsible for:

Accepting workload definitions

Scheduling decisions

Desired-state reconciliation

Policy enforcement

Typically communicates via:

REST APIs

gRPC

Orchestrator Data Plane

Node-level execution component responsible for:

Executing control plane decisions

Invoking CRI for container lifecycle

Calling CNI for networking

Calling CSI for storage

Does not perform global scheduling logic.

Northbound Interface

Interface through which higher-level systems or operators interact with the orchestrator (e.g., REST API).

Southbound Interface

Interface through which the orchestrator controls lower-level runtime components (e.g., CRI, CNI, CSI).

7. Security & Trust Interfaces
Secure Boot

Mechanism ensuring only cryptographically signed software components are executed during system boot.

Used for:

Firmware validation

Hypervisor integrity

TPM (Trusted Platform Module)

Hardware-based security module used for:

Secure key storage

Platform attestation

8. Architectural Classification Summary
Category	Examples
Hardware Interfaces	VT-x, VirtIO
Kernel Interfaces	POSIX, Netlink, Namespaces, cgroups
Container Standards	OCI Image, OCI Runtime
Orchestration Interfaces	CRI, CNI, CSI
Network Layers	L2, L3
Distribution Protocols	OCI Distribution (HTTPS/REST)
Security Mechanisms	Secure Boot, TPM
