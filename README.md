1. Short Description
Workload Virtualisation in Edge Avionics Hardware Perspective

Workload virtualisation in an edge avionics environment refers to the architectural abstraction of compute workloads from underlying physical avionics hardware through layered virtualization mechanisms.

In this architecture:

A Type 1 hypervisor is installed within the firmware-controlled boot stack.

The hypervisor abstracts CPU, memory, storage, and networking resources.

On top of the hypervisor, virtual machine(s) host a Guest Operating System.

Within the guest OS environment, an orchestration layer manages containerized workloads.

Containers provide lightweight workload isolation using kernel mechanisms.

This layered model enables:

Isolation of mission workloads

Deterministic resource allocation

Hardware abstraction

Controlled lifecycle management

Separation between base platform and application domain

In avionics environments, workload virtualisation must support:

Secure boot and trust chains

Fault containment

Mixed criticality separation

Controlled interface contracts

Certification-aligned architectural boundaries

2. Terms and Definitions
Type 1 Hypervisor

A bare-metal virtualization layer installed directly on hardware that manages and isolates virtual machines.

Virtual Machine (VM)

A logically isolated compute environment that emulates hardware resources and runs a guest operating system.

Guest Operating System (Guest OS)

An operating system running inside a virtual machine that provides system services such as networking and storage to higher-level components.

VirtIO

A standardized paravirtualized device interface used between hypervisor and guest OS for efficient virtual network and block device access.

POSIX

A standardized operating system interface (IEEE 1003.1) defining system calls between user-space applications and the OS kernel.

OCI (Open Container Initiative)

Industry standard defining:

Container image format

Container runtime behavior

Container distribution protocol

Includes:

OCI Image Specification

OCI Runtime Specification

OCI Distribution Specification

CRI (Container Runtime Interface)

A standardized interface between an orchestrator and a container runtime. Typically implemented via gRPC.

CNI (Container Network Interface)

A specification defining how container networking is configured and attached to virtual network infrastructure.

CSI (Container Storage Interface)

A specification defining how storage volumes are provisioned and attached to containers.

Namespaces

Kernel isolation mechanism separating process IDs, networking, filesystem mounts, and IPC.

cgroups

Kernel mechanism for resource limitation and accounting (CPU, memory, I/O).

L2 Traffic

Layer 2 (data-link layer) communication using MAC addressing and frame switching.

L3 Traffic

Layer 3 (network layer) communication using IP routing between networks.

Container Registry

A repository storing versioned container images accessible over HTTPS using OCI Distribution standards.

3. Key Architectural Drivers

The architecture is driven by the following principles:

3.1 Isolation and Fault Containment

Strong separation between workloads

Prevent cascading failures

Enable mixed criticality partitioning

3.2 Deterministic Resource Control

CPU pinning or reservation

Memory allocation guarantees

Controlled I/O bandwidth

Predictable scheduling

3.3 Hardware Abstraction

Decouple applications from hardware

Enable platform portability

Simplify hardware lifecycle transitions

3.4 Lifecycle Management

Independent update domains

Controlled upgrade procedures

Versioned workload deployment

3.5 Interoperability and Standards Compliance

Use of OCI, CRI, CNI, CSI

Use of VirtIO for virtualization efficiency

Use of POSIX for OS interface consistency

3.6 Security and Trust Boundaries

Secure Boot

Trusted hypervisor loading

Signed container images

Controlled northbound and southbound APIs

4. Requirements

(Customer-specific requirements intentionally omitted.)

5. Context Description
5.1 Layered Architectural Context
Edge Avionics Hardware
        ↓
Type 1 Hypervisor
        ↓
Guest OS (VM)
        ↓
Orchestrator
        ↓
Container Runtime
        ↓
Containers (Workloads)

5.2 Hypervisor and Guest OS Interaction

The hypervisor provides:

Virtual CPU via hardware virtualization extensions

Virtual memory mapping

Virtual block and network devices (e.g., VirtIO)

Interface Standards:

VT-x / AMD-V (hardware virtualization)

VirtIO (virtual device interface)

The Guest OS interacts with:

Virtual network device (VirtIO-net)

Virtual block device (VirtIO-blk)

Hypervisor-provided virtual hardware

5.3 Orchestrator Interaction with Guest OS

The orchestrator:

Exposes a northbound REST/gRPC API

Maintains desired workload state

Communicates with a node-level agent

Interfaces:

REST/gRPC (control plane API)

POSIX (via node agent to OS)

CRI (to container runtime)

CNI (to network plugin)

CSI (to storage plugin)

The orchestrator does not directly interact with hardware or hypervisor.

5.4 Virtual Network Creation

The orchestrator:

Invokes CNI plugin

CNI configures:

Network namespace

Virtual interfaces

Routing rules

CNI uses:

Netlink API (kernel networking interface)

Traffic flow:

Container → veth → virtual bridge → virtual NIC → hypervisor → physical NIC → L2/L3 network

5.5 Storage Interaction

Storage path:

Container runtime writes data

POSIX system calls invoked

Guest OS filesystem handles writes

Block layer sends I/O

VirtIO-blk driver passes to hypervisor

Hypervisor writes to physical storage

Interfaces involved:

POSIX

Kernel block subsystem

VirtIO

Physical disk driver

5.6 Orchestrator ↔ Container Runtime Interaction

Interface:

CRI (Container Runtime Interface)

Typically gRPC-based

Used for:

CreateContainer

StartContainer

StopContainer

RemoveContainer

This is a standardized abstraction.

5.7 Container Runtime ↔ Registry Interaction

Interface:

OCI Distribution Specification

HTTPS / REST API

Process:

Resolve image reference

Pull manifest

Download layers

Verify SHA digest

Store locally

The registry does not interact with hypervisor.

5.8 Container Creation Process

Container runtime:

Creates namespaces

Applies cgroups

Mounts layered filesystem

Starts container process

Standards involved:

OCI Runtime Specification

Linux namespaces

cgroups

Containers are processes, not VMs.

5.9 Upgrade Strategy
Base Layer Update

Firmware update

Hypervisor update

Guest OS update

May require reboot

Container Update

Pull new image

Replace container

Rolling update possible

No hypervisor change required

Separation of update domains increases system maintainability.

6. Identification of Architectural Building Blocks
6.1 Hardware Layer

CPU with virtualization support

Memory

Physical storage

Network interface

Secure boot firmware

6.2 Hypervisor Layer

Virtual CPU scheduler

Memory manager

Virtual device manager

Hypervisor management API

Virtual switch

6.3 Guest OS Layer

Kernel

VFS and filesystem

Block I/O subsystem

Network stack

POSIX interface

6.4 Orchestration Layer

Control plane API server

Scheduler

Policy engine

Node agent

Data plane executor

6.5 Container Runtime Layer

Image manager

Namespace manager

cgroup manager

Runtime executor

6.6 Networking Components

CNI plugin

Virtual bridge

Routing component

IP allocation service

6.7 Storage Components

CSI plugin

Filesystem

Block driver

Persistent storage backend

6.8 External Systems

Container registry

External L2/L3 network

Management systems

Architectural Summary

This workload virtualisation architecture:

Establishes clear separation between hardware, hypervisor, OS, orchestration, and workload layers.

Relies on standardized interfaces (VirtIO, POSIX, OCI, CRI, CNI, CSI).

Enables controlled lifecycle management.

Supports fault containment and deterministic behavior.

Maintains clean interface contracts for certification and system assurance.

If you would like, I can now generate:

A certification-oriented version (ARP4754A / DO-178C perspective)

A trust boundary and security architecture section

A failure propagation and isolation analysis

A formal Interface Control Document (ICD)

A version formatted for customer-facing concept documentation
