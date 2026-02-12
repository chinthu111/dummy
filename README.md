Avionics Hardware

The physical compute platform deployed in an aircraft or edge avionics environment, consisting of CPU, memory, storage, network interfaces, and peripheral devices.
It provides the foundational execution environment upon which the hypervisor operates.

2️⃣ BIOS (Basic Input/Output System) / Firmware

Low-level firmware executed during system startup that

Initializes hardware components

Performs integrity checks

Loads the hypervisor

In secure systems, it participates in Secure Boot and trust chain validation.

3️⃣ CPU (Central Processing Unit)

The hardware component responsible for executing instructions.
In virtualized environments, CPUs provide hardware virtualization extensions (e.g., VT-x / AMD-V) that allow the hypervisor to run multiple isolated virtual machines.

4️⃣ Memory

Physical RAM available on the hardware platform.
The hypervisor partitions and maps memory to virtual machines using hardware-assisted memory virtualization (e.g., EPT/NPT).

5️⃣ Hypervisor Management

The control interface used to configure and manage the hypervisor.
Functions include:

VM lifecycle management

Resource allocation

Device assignment (e.g., SR-IOV VF assignment)

Monitoring and configuration

May be exposed via API, CLI, or management console.

6️⃣ Guest Operating System

An operating system running inside a virtual machine.
It provides:

Process management

Networking stack

Storage stack

POSIX system call interface

It interacts with virtual devices provided by the hypervisor.

7️⃣ Virtual I/O

Virtualized representations of physical I/O devices presented to virtual machines.
Examples:

vNIC (virtual network interface card)

vDisk (virtual block device)

vConsole (virtual console interface)

Virtual I/O may be implemented using:

Paravirtualized drivers (e.g., VirtIO)

Hardware-assisted mechanisms (e.g., SR-IOV)

8️⃣ vNIC (Virtual Network Interface)

A virtualized network adapter presented to a VM.
It allows the guest OS to send and receive network traffic via the hypervisor or directly via assigned hardware (SR-IOV).

9️⃣ vDisk (Virtual Disk)

A virtual block storage device presented to a VM.
It abstracts underlying physical storage and is typically backed by local or network storage.

🔟 vConsole (Virtual Console)

A virtualized console interface allowing management or debugging access to a VM independent of network configuration.

1️⃣1️⃣ Network

The communication infrastructure enabling data exchange between systems.
In this architecture, it includes:

Physical network interfaces

Virtual networks

Layer 2 (MAC-based) and Layer 3 (IP-based) routing domains

1️⃣2️⃣ External Network

The physical or mission network outside the host platform.
It enables communication between virtualized workloads and external systems.

1️⃣3️⃣ Virtual Switch / Virtual Network

A software-based switching layer inside the hypervisor or guest OS that connects:

Virtual machines

Containers

Physical NICs

It forwards Layer 2 (and optionally Layer 3) traffic between endpoints.

1️⃣4️⃣ Storage

Persistent data storage subsystem, including:

Physical disks (NVMe/SSD)

Virtual disks

Filesystems

Block device layers

Provides durable data storage for workloads.

1️⃣5️⃣ Local Persistent Storage

Non-volatile storage physically attached to the avionics hardware.
Used to store:

VM images

Container images

Logs

Application data

1️⃣6️⃣ Storage Stack

The set of operating system components responsible for managing data persistence, including:

Virtual File System (VFS)

Filesystems

Block I/O subsystem

Device drivers

It translates file operations into block-level I/O.

1️⃣7️⃣ Storage Plugin

A component that allows the orchestration layer to dynamically provision and attach storage volumes to containers.
Often implements the Container Storage Interface (CSI) standard.

1️⃣8️⃣ Network Plugin

A component used by the orchestration layer to configure container networking.
It:

Creates virtual interfaces

Configures routing rules

Assigns IP addresses

Often implements the Container Network Interface (CNI) specification.

1️⃣9️⃣ Orchestration Layer

The control system responsible for managing containerized workloads across one or more nodes.
It performs:

Scheduling

Desired state reconciliation

Policy enforcement

Lifecycle management

It consists of:

Control Plane (global logic)

Data Plane (node-local execution)

2️⃣0️⃣ Containerisation Layer

The abstraction layer enabling applications to run in isolated execution environments (containers) that share the host OS kernel.
Provides:

Process isolation (namespaces)

Resource limitation (cgroups)

Image-based deployment

2️⃣1️⃣ Container Runtime

The component responsible for:

Pulling container images from a registry

Creating container filesystem layers

Configuring namespaces and cgroups

Starting and stopping container processes

It typically adheres to the OCI Runtime Specification.

2️⃣2️⃣ Workload Containers

Isolated execution instances of application software.
Each container:

Runs as a process in the guest OS

Has isolated networking and filesystem view

Operates within defined resource constraints
