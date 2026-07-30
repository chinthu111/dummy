
# Topology Builder Architecture Descriptions

This page gives a short description of the high-level design and the six
low-level design views.

## High-Level Design

The [high-level design](topology-builder-high-level-architecture.drawio) shows
the complete application landscape. It explains how users enter through Nginx,
authenticate with Keycloak, use the Streamlit UI and FastAPI, and interact with
workspace storage, deployment providers, GitLab, Artifactory, and the LLM
service.

## Low-Level Designs

The six views below are available in the
[low-level design workbook](topology-builder-low-level-design.drawio).

| LLD | Description |
| --- | --- |
| 1. Authentication and Authorization | Shows the Keycloak login flow, token validation, user roles, and workspace access checks. |
| 2. Workspace and Draft Persistence | Shows how user workspaces are created, loaded, autosaved, protected from conflicting updates, and stored in the Docker volume. |
| 3. Topology Generation | Shows how the design is validated and converted into a provider-neutral `topology.json`, including required SODENS customizations. |
| 4. Deployment Bundle Generation | Shows how topology and provider settings are converted into deterministic deployment files, a manifest, a SHA-256 identity, and a downloadable ZIP bundle. |
| 5. Provision and Publish | Shows how a generated bundle is provisioned through local CLI or GitLab CI, how job status and outputs are checked, and how artifacts are published. |
| 6. FastAPI Request Flow | Shows how an API request passes through authentication, workspace authorization, business services, storage, and the final response or error handling. |

Together, the HLD explains **what parts exist**, while the six LLD views explain
**how the important workflows operate internally**.
