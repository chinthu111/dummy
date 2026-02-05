Virtualisation Concept — Infrastructure Level (Defense / Safety-Critical Context)

Infrastructure-level virtualisation provides the foundational mechanisms for controlled resource abstraction, isolation, and execution assurance of software workloads on shared physical hardware. In defense and safety-critical systems, virtualisation is a key enabler for mixed-criticality operation, fault containment, and controlled evolution of system capabilities, while maintaining strict requirements on determinism, security, and system integrity.

This document analyses virtualisation from three complementary architectural perspectives:

Hypervisors, which provide hardware-level virtualisation and strong spatial and temporal isolation between workloads;

Containerisation, which virtualises execution environments at the operating system level to enable lightweight, modular, and portable software deployment for non-real-time and support functions; and

Orchestration, which governs the controlled placement, lifecycle management, and coordination of virtualised workloads across the infrastructure.

Each perspective addresses distinct architectural concerns such as isolation strength, real-time behaviour, fault tolerance, resource governance, and certification impact. While these concepts are often combined in practice, they are evaluated independently in this document to identify architectural drivers, trade-offs, and building blocks relevant to defense and safety-critical environments. This structured analysis supports informed selection and composition of virtualisation approaches aligned with mission requirements, assurance objectives, and long-term system sustainability.

Ultra-concise alternative (if needed for an executive summary)
