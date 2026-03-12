1. Platform Ownership & Responsibilities

Is Airbus responsible for installing and operating the OCPv/OpenShift platform on MD2?

At which stage will the MD2 OCPv environment be available for migration tool development and testing?

Will Airbus provide access to a pre-configured MD2 lab or staging environment?

Who is responsible for lifecycle management and upgrades of the OCPv platform?

2. Architecture & Platform Details

Can Airbus provide the target architecture documentation for MD2 (network, storage, compute)?

What OpenShift/OCPv version will be used in MD2?

What container runtime and orchestration policies will be used?

Will the VNFs run as containers on OpenShift or as VMs managed by oVirt on the platform?

3. Network & Switching Scope

Is the service provider responsible for implementing the Arista MLAG configuration, or only for documenting and validating the migration procedures?

Who is responsible for performing the physical switch replacement and cabling tasks during migration?

Are standard configuration templates for Arista switches available from Airbus?

Will Airbus provide network topology diagrams for MD1 and MD2 environments?

4. Migration Scope

What is the estimated number of clusters, servers, and VNFs to be migrated?

How many migration waves are expected between 2027–2029?

What downtime constraints exist during VNF migration?

Will Airbus define the migration schedule for each environment or site?

5. Tooling & Automation

Does Airbus have preferred programming languages or frameworks for migration tooling?

Are there existing internal automation frameworks that must be reused?

Should the migration tools integrate with Airbus CI/CD pipelines?

Will Airbus provide access to internal APIs or automation interfaces for infrastructure management?

6. Data Migration

What types of data must be migrated (VM images, configurations, databases, persistent volumes)?

Are there existing backup or replication mechanisms that should be used for migration?

What is the expected data volume per cluster or environment?

7. Testing & Validation

Will Airbus provide a dedicated test environment to validate migration tools and procedures?

What acceptance testing process will Airbus use for validating the migration tools?

Will Airbus provide reference workloads or VNFs for migration testing?

8. Security & Access

What access level will the service provider receive to MD1 and MD2 environments?

Are there specific Airbus security compliance requirements for the migration tools?

Will the service provider require Airbus-managed VPN or secure access mechanisms?

9. Documentation & Training

What documentation standards should be followed for migration procedures and tools?

In which format should training materials be delivered (Confluence, presentations, workshops)?

How many Airbus engineers are expected to participate in the training sessions?

10. Operational Support

What level of operational support is expected from the service provider during live migrations?

Will the service provider participate in migration execution or only provide tooling and guidance?

What SLAs are expected for maintenance of the migration tools until 2029?

11. Planning & Governance

What is the expected team composition from the service provider (roles and expertise)?

Will Airbus define sprint cadence and backlog priorities through Jira?

How will change management and scope updates be handled during the project lifecycle?

12. Risk & Dependency Clarification

What dependencies must be completed by Airbus before migration development can start?

What are the critical risks Airbus has identified for the MD1 → MD2 migration?
