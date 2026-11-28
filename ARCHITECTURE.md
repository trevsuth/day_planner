# Day Planner architecture

Day Planner is a personal tool for daily planning, project management,
graph notes, and local Markdown and Mermaid previews. The design assumes one
primary user and up to five concurrent users. Production means a single k3s
node on a repurposed laptop with limited CPU and memory. Workstation
development can use Docker Compose or native frontend and API processes.
Maintenance downtime is acceptable. Recoverable data is more important
than uninterrupted availability.

## Components

```mermaid
flowchart LR
    Browser --> Entry["k3s Ingress or Compose web port"]
    Entry --> Web["Nginx · Planner, Projects, Graph, Viewer"]
    Entry -->|k3s API routes| API["FastAPI · Planner, Projects, Graph"]
    Web -->|Compose API proxy| API
    API --> DB[("PostgreSQL 17")]
    Migration["One-shot release migration"] --> DB
    DB --> Backup["Nightly pg_dump and off-device export"]
```

| Component | Responsibility |
| --- | --- |
| `web/` | React Planner and Projects views, shared navigation and API client, and responsive frontend domain helpers. |
| `obsidian-arrow/` | Independently buildable Graph editor. Hosted mode uses the suite API. Standalone mode retains its own storage adapters. |
| `viewer/` | Browser-side Markdown and Mermaid rendering at `/viewer/`. Source files stay in the browser. |
| `app_planner/`, `app_projmgmt/`, `app_graph/` | One FastAPI application. Routers handle HTTP, services enforce application rules, and persistence modules use SQL through psycopg. The Textual client shares Planner and Projects application code. |
| `app_validation/` | Stateless document, character, Python regex, SQL translation, JSON Schema, XSD, and config diff operations used by the web UI, API, and MCP. Python regex and schema checks run in time-limited subprocesses. |
| `app_viewer/` | Stateless Markdown preview API and Mermaid source extraction for programmatic callers. |
| `app_planner/mcp_server.py` | Optional stdio and loopback HTTP process that calls suite services directly. Tools are read-only by default. |
| Nginx | Serves all hosted static bundles from one image. Compose also uses it as the same-origin API proxy. Independent frontend builds preserve local development workflows. |

## Module layout

| Module | Python | Browser code | Guide |
| --- | --- | --- | --- |
| Planner | `app_planner/` | `web/src/planner/` | [Planner](docs/planner.md) |
| Projects | `app_projmgmt/` | `web/src/projects/` | [Projects](docs/projects.md) |
| Graph | `app_graph/` | `obsidian-arrow/src/` | [Graph](obsidian-arrow/README.md) |
| Viewer | `app_viewer/` | `viewer/src/` | [Viewer](viewer/README.md) |
| Validation | `app_validation/` | `web/src/validation/` | [Validation](docs/validation.md) |
| Calculator | — | `web/src/calculator/` | [Calculator](docs/calculator.md) |
| Suite Search | `app_planner/search.py` | `web/src/search/` | [Search](docs/search.md) |

Use `api.py` for domain HTTP routes, `models.py` for shared request or
response models, and `database.py` for persistence when the module needs
it. Give substantial operations descriptive names, such as `preview.py` and
`config_diff.py`. Planner routes live in `app_planner/routes.py` because
`app_planner/api.py` is the suite entry point. Browser bundles for Graph and
Viewer keep their independent build entry points. Calculator uses browser-only functions in
`web/src/domain/`. Python tests live under
`tests/` and browser workflows under `web/e2e/`.

## Storage and changes

PostgreSQL stores Planner entries and their project links, project cards and
activity, the shared Graph document, and Graph attachment bytes. A Graph save
checks the revision and stores document and attachment changes in one
transaction. Most API operations use short-lived psycopg connections scoped
to the operation. Database configuration comes from the environment.
Optional `DATABASE_SCHEMA` isolates schemas for development and tests.
Suite search queries Planner, Projects, and hosted Graph in PostgreSQL.
A project card may store the ID of a Graph note as its runbook link.

Versioned SQL has one migration runner. The k3s release Job and Compose
migration service run that command before application rollout. Workstation
commands can run `just db-migrate` explicitly. API startup and ordinary
connections do not modify schema. Prefer additive SQL that lets the previous
API serve traffic while migrations run and supports image rollback. Plan
schema-incompatible changes as maintenance and document recovery before
shipping them.

## Deployment and recovery

Compose uses a named database volume and builds the same two application image
targets as CI. K3s uses single-replica Deployments and Services for web and API,
an Ingress, a ConfigMap for the web proxy upstream, and a Secret for database
settings. The PostgreSQL StatefulSet owns the data PVC. Resources, probes,
and deliberate rollout checks fit a single node. Keep access on a trusted
network or behind an authenticated HTTPS boundary.

The CI workflow groups application tests, SonarQube Cloud analysis, image
scans, and Kustomize validation into named jobs with run summaries. The
application job produces three coverage reports that the SonarQube job
downloads for eligible pull requests and pushes to main. Tagged releases
publish versioned images to GHCR. The operator deploys a matching tagged
Kustomize overlay pinned to the published digests. The cluster is updated
through an explicit context with preflight, migration, and rollout checks.
MCP is launched separately when a client needs it. See the [MCP guide](docs/mcp.md).
See the [deployment and recovery runbook](deploy/k3s/README.md).

Nightly PostgreSQL archives provide quick recovery. Schedule copies on
separate storage, keep deployment configuration and credentials recoverable,
and rehearse restoration into disposable PostgreSQL. Verify representative
data and attachment downloads. Monitor scheduled completion and off-device
freshness independently of restore rehearsals.

## Decisions and non-goals

Keep features in existing domain modules where practical. Add a deployment
boundary when it has a distinct runtime or operational requirement. Prefer
PostgreSQL transactions and Kubernetes primitives. Justify dependencies,
abstractions, and resource increases with a concrete problem. Keep Compose
and k3s compatible by injecting deployment configuration at runtime.

Multi-tenancy, horizontal scaling, highly available or distributed
PostgreSQL, multiple regions, public SaaS operation, and zero-downtime
maintenance are outside the project scope.
