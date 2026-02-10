Term	Definition	Communicates With	Purpose in Architecture
Hardware Platform	Physical server containing CPU, memory, PCIe devices, NIC, and IOMMU.	Hypervisor	Provides compute and I/O resources to virtualized system.
SR-IOV Capable NIC	A PCIe network interface card that supports Single Root I/O Virtualization and can expose multiple Virtual Functions (VFs).	PF Driver, IOMMU, VFs	Enables hardware-level virtualization of network interface.
PF (Physical Function)	The primary PCIe function of the NIC responsible for device configuration and VF management.	PF Driver (Parent Partition), IOMMU	Controls and configures SR-IOV capabilities.
VF (Virtual Function)	Lightweight PCIe function derived from PF that can be assigned directly to a VM for direct hardware access.	Guest OS VF Driver, IOMMU	Provides near bare-metal I/O performance to VM.
IOMMU (Input–Output Memory Management Unit)	Hardware component that enforces DMA isolation between devices and memory regions.	Hypervisor, PF, VFs	Ensures secure and isolated direct memory access for SR-IOV devices.
Hyper-V Hypervisor	Type 1 hypervisor layer that runs directly on hardware and manages virtual machines.	Parent Partition, VMs, IOMMU	Controls VM lifecycle, resource allocation, and device assignment.
Parent Partition (Management OS)	Special privileged VM (root partition) created by Hyper-V that hosts management services and device drivers.	Hypervisor, PF Driver, VF Manager	Acts as control domain for device management and VM orchestration.
PF Driver	Network driver loaded in the Parent Partition that manages the physical NIC and enables SR-IOV features.	PF, VF Manager	Configures NIC, enables creation of VFs.
VF Manager	Hypervisor-level logic responsible for creating, allocating, and assigning Virtual Functions to VMs.	Hypervisor, Parent Partition, VMs	Assigns specific VFs to selected virtual machines.
VM (Virtual Machine)	Isolated guest environment running on the hypervisor.	Hypervisor, VF (if assigned)	Hosts workload requiring network access.
Guest OS	Operating system running inside a VM.	VF Driver, Hypervisor (virtual CPU/memory)	Executes applications and uses assigned virtual devices.
VF Driver	Driver inside the Guest OS that controls the assigned Virtual Function.	VF (hardware), IOMMU	Enables direct NIC access from VM.
External Network (L2/L3)	Physical network infrastructure external to the host.	NIC (PF/VF)	Provides communication outside host boundary.
