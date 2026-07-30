# Topology Builder Architecture Descriptions

This page gives a short description of the high-level design and the six
low-level design views.

## About the Tool

Topology Builder is a Python application for designing and deploying virtual
lab infrastructure. Users define assets, nodes, interfaces, networks, compute,
and storage through a Streamlit web interface. The application validates this
design, generates a provider-neutral `topology.json`, and creates a
provider-specific Terraform or OpenTofu deployment bundle.

The normal workflow is:

```text
Design -> Validate -> Generate topology.json -> Configure provider
       -> Generate deployment bundle -> Provision or publish
```

The tool generates concrete provider bundles for STACKIT, VMware Cloud
Foundation/vSphere, and Proxmox. IONOS Cloud is available as a scaffold
provider profile for further adapter development. SODENS is handled as a
special design mode during topology generation.

## Development Stack

| Technology or library | Purpose |
| --- | --- |
| Python 3.11 | Main programming language and application runtime. |
| Streamlit | Provides the interactive browser-based user interface. |
| FastAPI and Uvicorn | Provide authenticated backend API endpoints and the API server. |
| Pydantic | Defines and validates structured application and API data. |
| Pandas | Supports table-based data preparation and display. |
| Graphviz | Creates topology visualizations. |
| Authlib, PyJWT and HTTPX | Support OIDC login, token validation, and HTTP communication. |
| Pytest | Runs automated unit and workflow tests. |

The code is separated into UI, API, authentication, topology generation,
deployment generation, provider adapters, publishing, repositories, and
service modules. This keeps provider-specific behaviour separate from the
provider-neutral topology model.

## Generated Results

The main result for a user is a repeatable deployment package containing:

- `topology.json`
- Terraform or OpenTofu configuration files
- provider mappings and non-secret setting placeholders
- a deployment manifest and SHA-256 bundle identity
- a downloadable ZIP file

The deployment bundle can be used with a local Terraform/OpenTofu CLI or sent
through GitLab CI. Generated artifacts can also be published to configured
GitLab or Artifactory destinations.

## Container Deployment

The application code is built once as the `topo-gen` Docker image. The same
image runs two different processes:

| Container | Purpose |
| --- | --- |
| `topo-gen-ui` | Runs the Streamlit application on port `8501`. |
| `topo-gen-api` | Runs the FastAPI application with Uvicorn on port `8000`. |
| `topo-gen-keycloak` | Provides login, OIDC authentication, users, and roles. |
| `topo-gen-keycloak-db` | Uses PostgreSQL to persist Keycloak data. |
| `topo-gen-proxy` | Uses Nginx to expose the UI, API, and Keycloak through one public host and port. |

Docker Compose starts and connects these containers. Docker volumes preserve
workspace data and the Keycloak database across container restarts.
Configuration and secrets are supplied through environment files such as
`.env.auth` and `.env.llm`; they should not be included inside the application
image.

The application is therefore packaged as a container image, while its
user-facing output is an infrastructure deployment bundle. It does not
currently generate workload container images from a topology.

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
