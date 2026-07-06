# Blooquality — On-Premise Architecture & Minimum Infrastructure Requirements

> **Purpose**: Define the base architecture and minimum obligatory infrastructure requirements for clients that need to run Blooquality fully on-premise due to legal/regulatory compliance.
>
> **Date**: March 2026

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Cloud vs On-Premise — Key Differences](#2-cloud-vs-on-premise--key-differences)
3. [On-Premise Architecture Diagram](#3-on-premise-architecture-diagram)
4. [Component Breakdown](#4-component-breakdown)
5. [Minimum Hardware Requirements](#5-minimum-hardware-requirements)
6. [Network Requirements](#6-network-requirements)
7. [Software Prerequisites](#7-software-prerequisites)
8. [Storage Architecture](#8-storage-architecture)
9. [Security Considerations](#9-security-considerations)
10. [Deployment Topology](#10-deployment-topology)
11. [Scaling Considerations](#11-scaling-considerations)
12. [Appendix: Environment Variables Changes](#appendix-environment-variables-changes)

---

## 1. Executive Summary

The on-premise deployment replaces all GCP-managed services with self-hosted equivalents while maintaining the same application behavior. The key architectural changes are:

| Cloud Component | On-Premise Replacement | Reason |
|---|---|---|
| **etcd** (multi-tenant config) | **Removed / Static config** | Single tenant — no dynamic DB routing needed |
| **GCP Cloud Storage (GCS)** | **MinIO** (S3-compatible object storage) | Spark job config files need object storage |
| **Cloud SQL (GCP PostgreSQL)** | **Self-hosted PostgreSQL** | Client-managed database |
| **GKE (Google Kubernetes Engine)** | **K3s / RKE2 / kubeadm** | Client-managed Kubernetes cluster |
| **Artifact Registry (GCR)** | **Harbor** (container registry) | Store Docker images locally |
| **Keycloak (Blootech-hosted)** | **Self-hosted Keycloak** | Authentication stays on-premise |
| **Istio (service mesh)** | **NGINX Ingress Controller** | Simpler ingress for single-tenant |

---

## 2. Cloud vs On-Premise — Key Differences

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                          CLOUD (Current SaaS)                                │
│                                                                              │
│  User → Istio GW → Frontend → Orchestrator API ──→ etcd (tenant lookup)     │
│                                      │                    │                  │
│                                      ├──→ RuleMaker API   │                  │
│                                      ├──→ GCS Bucket      │                  │
│                                      ├──→ Cloud SQL ←─────┘                  │
│                                      └──→ GKE + Spark Operator + YuniKorn   │
│                                                ├── Profiling Job             │
│                                                ├── Diagnosis Job             │
│                                                └── Remediation Job           │
│  Multi-tenant: N clients sharing infrastructure                              │
└──────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────┐
│                        ON-PREMISE (Single Client)                            │
│                                                                              │
│  User → NGINX Ingress → Frontend → Orchestrator API (static DB config)      │
│                                      │                                       │
│                                      ├──→ RuleMaker API                      │
│                                      ├──→ MinIO (object storage)             │
│                                      ├──→ PostgreSQL (local)                 │
│                                      └──→ K8s + Spark Operator               │
│                                                ├── Profiling Job             │
│                                                ├── Diagnosis Job             │
│                                                └── Remediation Job           │
│  Single-tenant: dedicated infrastructure for one client                      │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. On-Premise Architecture Diagram

```
                          ┌──────────────────────────────────────────────────────────────────────────┐
                          │                    CLIENT ON-PREMISE INFRASTRUCTURE                       │
                          │                    (Kubernetes Cluster — K3s / RKE2)                      │
                          │                                                                          │
                          │   ┌─────────────────────────────────────────────────────────┐             │
                          │   │                   INGRESS LAYER                          │             │
  ┌──────────┐            │   │                                                         │             │
  │          │  HTTPS     │   │   ┌──────────────────────┐                              │             │
  │   User   │───────────────▶│   │  NGINX Ingress       │                              │             │
  │ (Browser)│            │   │   │  Controller           │                              │             │
  └──────────┘            │   │   │  (TLS Termination)    │                              │             │
                          │   │   └───────┬──────┬───────┘                              │             │
                          │   └───────────┼──────┼──────────────────────────────────────┘             │
                          │               │      │                                                    │
                          │         ┌─────┘      └──────┐                                             │
                          │         ▼                    ▼                                             │
                          │   ┌──────────────┐   ┌──────────────────┐                                 │
                          │   │              │   │                  │                                  │
                          │   │   Frontend   │   │  Keycloak OIDC   │                                 │
                          │   │   (Next.js)  │   │  (Auth Server)   │                                 │
                          │   │              │   │                  │                                  │
                          │   └──────┬───────┘   └────────┬─────────┘                                 │
                          │          │                    │                                            │
                          │          │   API calls        │  JWT validation                            │
                          │          │  (authenticated)   │                                            │
                          │          ▼                    │                                            │
                          │   ┌──────────────────────────────────────────────────┐                     │
                          │   │            APPLICATION LAYER                      │                     │
                          │   │                                                  │                     │
                          │   │  ┌─────────────────────┐  ┌──────────────────┐   │                     │
                          │   │  │                     │  │                  │   │                     │
                          │   │  │  Orchestrator API   │──│  RuleMaker API   │   │                     │
                          │   │  │  (blooquality-api)  │  │  (shared rules)  │   │                     │
                          │   │  │  Quarkus / Java 21  │  │                  │   │                     │
                          │   │  │                     │  └──────────────────┘   │                     │
                          │   │  └──┬──────┬───────┬───┘                         │                     │
                          │   │     │      │       │                             │                     │
                          │   └─────┼──────┼───────┼─────────────────────────────┘                     │
                          │         │      │       │                                                   │
                          │    ┌────┘      │       └──────────┐                                        │
                          │    ▼           ▼                  ▼                                        │
                          │  ┌────────┐  ┌──────────────┐  ┌─────────────────────────────────────┐     │
                          │  │        │  │              │  │         SPARK JOB LAYER              │     │
                          │  │ MinIO  │  │ PostgreSQL   │  │                                     │     │
                          │  │(S3 API)│  │ (Tenant DB)  │  │  ┌───────────────────────┐          │     │
                          │  │        │  │              │  │  │  Spark Operator       │          │     │
                          │  │ Config │  │ bq_internal  │  │  │  (Kubeflow)           │          │     │
                          │  │ files  │  │ bq_results   │  │  └───────────┬───────────┘          │     │
                          │  │ for    │  │ tenant_data  │  │              │                      │     │
                          │  │ Spark  │  │              │  │    ┌────────┼────────┐              │     │
                          │  │        │  │              │  │    ▼        ▼        ▼              │     │
                          │  └────────┘  └──────────────┘  │ ┌──────┐┌──────┐┌───────────┐      │     │
                          │                                │ │ Prof ││ Diag ││ Remed     │      │     │
                          │                                │ │ Job  ││ Job  ││ Job       │      │     │
                          │                                │ │(Spark││(Spark││(Spark     │      │     │
                          │                                │ │ Pod) ││ Pod) ││ Pod)      │      │     │
                          │                                │ └──┬───┘└──┬───┘└─────┬─────┘      │     │
                          │                                │    │       │          │             │     │
                          │                                │    └───────┼──────────┘             │     │
                          │                                │            │ read/write             │     │
                          │                                │            ▼                        │     │
                          │                                │     ┌──────────────┐                │     │
                          │                                │     │ PostgreSQL   │                │     │
                          │                                │     │ (Tenant DB)  │                │     │
                          │                                │     └──────────────┘                │     │
                          │                                └────────────────────────────────────┘     │
                          │                                                                          │
                          │   ┌──────────────────────────────────────────────────┐                     │
                          │   │            INFRASTRUCTURE LAYER                   │                     │
                          │   │                                                  │                     │
                          │   │  ┌─────────────┐  ┌──────────────┐               │                     │
                          │   │  │   Harbor     │  │ Prometheus   │               │                     │
                          │   │  │  (Container  │  │ + Grafana    │               │                     │
                          │   │  │   Registry)  │  │ (Monitoring) │               │                     │
                          │   │  └─────────────┘  └──────────────┘               │                     │
                          │   │                                                  │                     │
                          │   └──────────────────────────────────────────────────┘                     │
                          │                                                                          │
                          └──────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Component Breakdown

### 4.1 Orchestrator API (blooquality-api) — `REQUIRED`
The core Java/Quarkus application that manages all CRUD operations, orchestrates Spark jobs, and serves the frontend.

- **Changes for on-premise**:
  - **Remove etcd dependency**: Since there's only one tenant, database connection is configured via static environment variables (`QUARKUS_DATASOURCE_*`) or a static config file instead of dynamic etcd lookups. The `EtcdService`, `InternalTenantResolver`, and `InternalTenantConnectionResolver` can be simplified or replaced with a static single-tenant `DatabaseConfigProvider`.
  - **Replace GCS with MinIO**: The `StorageService` must be updated to use the S3-compatible API (MinIO) instead of `com.google.cloud.storage`. Use the `software.amazon.awssdk:s3` SDK or the MinIO Java SDK.
  - **Remove CloudSQL socket factory**: Direct PostgreSQL JDBC connection (`jdbc:postgresql://host:5432/dbname`) instead of CloudSQL IAM auth.
  - **Replace `CONFIG_SOURCE` env var in Spark jobs**: Change from `gcs` to `s3` (MinIO).

| Resource | Allocation |
|---|---|
| CPU | 500m request / 1 core limit |
| Memory | 1 Gi request / 2 Gi limit |
| Replicas | 1 (minimum), 2 (recommended for HA) |

### 4.2 Frontend (Next.js) — `REQUIRED`
The web UI that users interact with for managing data sources, rules, findings, and fix plans.

| Resource | Allocation |
|---|---|
| CPU | 200m request / 500m limit |
| Memory | 256 Mi request / 512 Mi limit |
| Replicas | 1 |

### 4.3 RuleMaker API — `REQUIRED`
CRUD service for shared/external rules. Called by the Orchestrator to generate rule configurations for Spark jobs.

| Resource | Allocation |
|---|---|
| CPU | 200m request / 500m limit |
| Memory | 512 Mi request / 1 Gi limit |
| Replicas | 1 |

### 4.4 PostgreSQL Database — `REQUIRED`
Stores all application data across three schemas:

| Schema | Purpose |
|---|---|
| `bq_internal` | Application metadata: sources, rules, findings, fix plans, subsidiaries |
| `bq_results` | Spark job results: profiling stats, diagnosis findings |
| `tenant_data` | The client's actual data tables that get profiled/diagnosed/remediated |

**Changes for on-premise**:
- Direct TCP connection (no CloudSQL proxy)
- Standard PostgreSQL user/password authentication
- The three schemas above can coexist in a **single PostgreSQL instance** (recommended for simplicity) or separate instances (for performance isolation)

| Resource | Allocation |
|---|---|
| CPU | 2 cores (minimum), 4 cores (recommended) |
| Memory | 4 Gi (minimum), 8 Gi (recommended) |
| Storage | 50 Gi (minimum), scales with client data volume |

### 4.5 Keycloak (OIDC Auth Server) — `REQUIRED`
Manages authentication, authorization, and user identity. Issues JWT tokens consumed by the Orchestrator API.

**Changes for on-premise**:
- Deployed as a container in the same K8s cluster
- Requires its own PostgreSQL database (can share the same PostgreSQL instance on a different database)
- The client must create a `blooquality` realm with appropriate roles (`admin`, `subsidiary_user`, `user`)

| Resource | Allocation |
|---|---|
| CPU | 500m request / 1 core limit |
| Memory | 1 Gi request / 2 Gi limit |
| Storage | 1 Gi (for Keycloak DB) |
| Replicas | 1 (minimum), 2 (recommended for HA) |

### 4.6 MinIO (Object Storage) — `REQUIRED`
Replaces GCP Cloud Storage. Used to store Spark job configuration JSON files that are uploaded by the Orchestrator and read by Spark driver pods.

**Why MinIO?**
- S3-compatible API (industry standard)
- Lightweight, single-binary deployment
- Runs natively on Kubernetes
- Spark has native S3A filesystem support

| Resource | Allocation |
|---|---|
| CPU | 500m request / 1 core limit |
| Memory | 1 Gi request / 2 Gi limit |
| Storage | 20 Gi (minimum) — config files are small (~KB each) |

### 4.7 Kubernetes Cluster — `REQUIRED`
Hosts all containers and orchestrates Spark jobs. Recommended distributions for on-premise:

| Distribution | Best For |
|---|---|
| **K3s** | Lightweight, edge, small teams (recommended for minimal setup) |
| **RKE2** | Enterprise Rancher-managed clusters |
| **kubeadm** | Standard upstream Kubernetes |

### 4.8 Spark Operator (Kubeflow) — `REQUIRED`
Watches for `SparkApplication` CRDs created by the Orchestrator and deploys the Spark driver + executor pods.

| Resource | Allocation |
|---|---|
| CPU | 200m request / 500m limit |
| Memory | 256 Mi request / 512 Mi limit |

### 4.9 Spark Jobs (Profiling, Diagnosis, Remediation) — `REQUIRED`
Ephemeral PySpark containers that process data quality operations.

Each Spark job consists of:
- **1 Driver pod**: Coordinates the Spark application
- **1+ Executor pod(s)**: Performs the actual data processing

| Component | CPU | Memory | Memory Overhead |
|---|---|---|---|
| Driver | 100m req / 700m limit | 1 Gi | 512 Mi |
| Executor | 100m req / 700m limit | 1 Gi | 512 Mi |

> **Note**: Spark jobs are ephemeral — they spin up, process data, write results to PostgreSQL, and terminate. At peak, up to **3 jobs** could run simultaneously (profiling + diagnosis + remediation), but typically only **1 runs at a time**.

### 4.10 Harbor (Container Registry) — `REQUIRED`
Stores all Docker images locally (Orchestrator, Frontend, RuleMaker, Spark job images).

| Resource | Allocation |
|---|---|
| CPU | 500m request / 1 core limit |
| Memory | 1 Gi request / 2 Gi limit |
| Storage | 50 Gi (for container images) |

### 4.11 NGINX Ingress Controller — `REQUIRED`
Routes external HTTPS traffic to internal services. Replaces Istio Gateway for simplicity in a single-tenant deployment.

| Resource | Allocation |
|---|---|
| CPU | 200m request / 500m limit |
| Memory | 256 Mi request / 512 Mi limit |

### 4.12 Prometheus + Grafana (Monitoring) — `RECOMMENDED`
The Orchestrator API exposes Prometheus metrics on the management port (9000). Monitoring is recommended but not strictly required.

| Resource | Allocation |
|---|---|
| CPU | 500m total |
| Memory | 1 Gi total |
| Storage | 20 Gi (metrics retention) |

### 4.13 etcd — `REMOVED`
**Not needed for on-premise**. In the cloud architecture, etcd stores per-tenant database connection configs (`/blooquality/config_db/{tenant}`). Since on-premise is single-tenant, the database connection is configured statically via environment variables.

### 4.14 YuniKorn (Batch Scheduler) — `OPTIONAL`
In the cloud architecture, YuniKorn manages Spark job scheduling across multiple tenants. For a single-tenant on-premise deployment, the default Kubernetes scheduler is sufficient. Set `JOBS_USE_YUNIKORN=false`.

---

## 5. Minimum Hardware Requirements

### 5.1 Minimum Viable Setup (Small — Up to 10M rows)

The absolute minimum to run the full application stack. Suitable for clients with moderate data volumes.

**Single-Node Cluster (Development / PoC)**:

| Resource | Specification |
|---|---|
| **CPU** | 8 cores (x86_64) |
| **RAM** | 32 GB |
| **Storage (OS + K8s)** | 100 GB SSD |
| **Storage (Data — PostgreSQL)** | 100 GB SSD (scales with data) |
| **Storage (Object Storage — MinIO)** | 50 GB SSD |
| **Storage (Container Registry)** | 50 GB SSD |
| **Network** | 1 Gbps NIC |
| **OS** | Ubuntu 22.04 LTS / RHEL 9 / Rocky Linux 9 |

**Breakdown (single node)**:

| Component | CPU | RAM | Storage |
|---|---|---|---|
| Kubernetes system (kubelet, coredns, etc.) | 1 core | 2 GB | — |
| NGINX Ingress | 0.5 core | 0.5 GB | — |
| Keycloak | 1 core | 2 GB | — |
| Orchestrator API | 1 core | 2 GB | — |
| RuleMaker API | 0.5 core | 1 GB | — |
| Frontend | 0.5 core | 0.5 GB | — |
| PostgreSQL | 2 cores | 4 GB | 100 GB |
| MinIO | 0.5 core | 1 GB | 50 GB |
| Harbor | 1 core | 2 GB | 50 GB |
| Spark Operator | 0.5 core | 0.5 GB | — |
| Spark Job (peak: 1 driver + 1 executor) | 1.5 cores | 4 GB | — |
| Monitoring (Prometheus + Grafana) | 0.5 core | 1 GB | 20 GB |
| **OS & buffer** | ~1 core | ~3 GB | — |
| **TOTAL** | **~8 cores** | **~24 GB** | **~220 GB** |

> ⚠️ A single-node setup has **no high availability**. If the node goes down, the entire application is unavailable.

---

### 5.2 Recommended Setup (Medium — Up to 100M rows)

A proper production deployment with **3 nodes** for high availability.

| Node Role | Count | CPU | RAM | Storage |
|---|---|---|---|---|
| **Control Plane + Worker** | 3 | 8 cores each | 32 GB each | 200 GB SSD each |
| **Dedicated DB Server** (optional) | 1 | 4 cores | 16 GB | 500 GB SSD |
| **Total** | 3–4 nodes | 28–32 cores | 112–128 GB | 1.1–1.3 TB |

**Advantages:**
- K8s control plane HA (3 masters)
- Pod rescheduling if a node fails
- Spark jobs can run on any node
- PostgreSQL can run on a dedicated server for performance isolation

---

### 5.3 Large Setup (100M+ rows)

For clients with large data volumes and frequent Spark job execution.

| Node Role | Count | CPU | RAM | Storage |
|---|---|---|---|---|
| **Control Plane** | 3 | 4 cores each | 16 GB each | 100 GB SSD |
| **Worker Nodes** | 3–5 | 16 cores each | 64 GB each | 200 GB SSD each |
| **Dedicated DB Server** | 1 | 8 cores | 32 GB | 1 TB NVMe SSD |
| **Total** | 7–9 | 68–108 cores | 272–400 GB | 1.7–2.3 TB |

---

## 6. Network Requirements

| Requirement | Specification |
|---|---|
| **Internal network** | 1 Gbps minimum between all nodes (10 Gbps recommended) |
| **External access** | HTTPS (443) inbound for user access |
| **DNS** | Internal DNS resolution for service discovery (provided by K8s CoreDNS) |
| **TLS Certificates** | Client must provide TLS certificates for HTTPS, or use Let's Encrypt with cert-manager |
| **Firewall rules** | Allow intra-cluster communication on all ports between nodes |
| **Internet access** | NOT required after initial setup (all images are in Harbor) |

### Ports Used

| Port | Service | Direction |
|---|---|---|
| 443 | NGINX Ingress (HTTPS) | Inbound |
| 6443 | Kubernetes API Server | Internal |
| 5432 | PostgreSQL | Internal |
| 9000 | MinIO API | Internal |
| 9001 | MinIO Console | Internal |
| 8080 | Orchestrator API | Internal |
| 8443 | Keycloak | Internal |
| 9090 | Prometheus | Internal |
| 3000 | Grafana | Internal (or exposed via Ingress) |

---

## 7. Software Prerequisites

All software runs containerized on Kubernetes. The client needs:

| Software | Version | Purpose |
|---|---|---|
| **Kubernetes** (K3s/RKE2/kubeadm) | 1.28+ | Container orchestration |
| **Helm** | 3.x | Package manager for K8s |
| **kubectl** | matching K8s version | Cluster management CLI |
| **Container Runtime** | containerd (bundled with K3s/RKE2) | Run containers |

### Helm Charts / Operators to Deploy

| Chart | Source | Purpose |
|---|---|---|
| `ingress-nginx` | kubernetes.github.io/ingress-nginx | Ingress controller |
| `keycloak` | bitnami/keycloak | OIDC authentication |
| `postgresql` | bitnami/postgresql | Database |
| `minio` | minio/minio | Object storage |
| `harbor` | goharbor/harbor-helm | Container registry |
| `spark-operator` | kubeflow/spark-operator | Spark job management |
| `prometheus-stack` | prometheus-community/kube-prometheus-stack | Monitoring |
| `blooquality-api` | (provided by Blootech) | Orchestrator |
| `blooquality-frontend` | (provided by Blootech) | Frontend |
| `blooquality-rulemaker` | (provided by Blootech) | RuleMaker |

---

## 8. Storage Architecture

### Cloud (Current)
```
Orchestrator → GCS Bucket (gs://internal-infrab/quality/spark-args/...)
Spark Jobs   → Read config from GCS via gs:// protocol
```

### On-Premise (New)
```
Orchestrator → MinIO (s3://blooquality/quality/spark-args/...)
Spark Jobs   → Read config from MinIO via s3a:// protocol (Hadoop S3A connector)
```

### MinIO Setup
- **Bucket name**: `blooquality`
- **Access**: Internal only (not exposed outside the cluster)
- **Lifecycle policy**: Auto-delete config files older than 7 days (they are ephemeral)
- **Storage class**: `STANDARD` (single copy is fine since configs are regenerated per job)

### PostgreSQL Schema Layout

```
PostgreSQL Instance
├── Database: keycloak_db        ← Keycloak auth data
├── Database: rulemaker_db       ← RuleMaker service data
└── Database: blooquality_db     ← Main application database
    ├── Schema: bq_internal      ← Sources, rules, findings, fix plans, etc.
    ├── Schema: bq_results       ← Spark job results (profiling, diagnosis)
    └── Schema: tenant_data      ← Client's actual data tables
```

---

## 9. Security Considerations

| Area | Recommendation |
|---|---|
| **TLS/HTTPS** | All external traffic encrypted via TLS at the Ingress level |
| **Internal mTLS** | Optional: Use a service mesh or K8s NetworkPolicies for pod-to-pod encryption |
| **Database auth** | Standard PostgreSQL user/password (no IAM auth needed on-premise) |
| **Keycloak** | Configure strong password policies, MFA if required by client regulations |
| **RBAC** | Kubernetes RBAC for limiting who can access what in the cluster |
| **Network Policies** | Restrict pod-to-pod communication to only necessary paths |
| **Image signing** | Harbor supports Notary for image signing & verification |
| **Secrets management** | Use Kubernetes Secrets (encrypted at rest) or HashiCorp Vault |
| **Backup** | Regular PostgreSQL backups (pg_dump or pgBackRest), MinIO versioning |
| **Audit logging** | Keycloak provides authentication audit logs; K8s audit logging for API access |

---

## 10. Deployment Topology

### Option A: All-in-Kubernetes (Recommended for simplicity)

Everything runs inside the Kubernetes cluster, including PostgreSQL.

```
┌────────────────────────────────────────────────────┐
│              Kubernetes Cluster (3 nodes)           │
│                                                    │
│  Node 1 (Control Plane + Worker)                   │
│  ├── Ingress Controller                            │
│  ├── Keycloak                                      │
│  └── Frontend                                      │
│                                                    │
│  Node 2 (Control Plane + Worker)                   │
│  ├── Orchestrator API                              │
│  ├── RuleMaker API                                 │
│  ├── MinIO                                         │
│  └── Harbor                                        │
│                                                    │
│  Node 3 (Control Plane + Worker)                   │
│  ├── PostgreSQL (with persistent volume)           │
│  ├── Spark Operator                                │
│  ├── Prometheus + Grafana                          │
│  └── [Spark Jobs run here dynamically]             │
│                                                    │
└────────────────────────────────────────────────────┘
```

### Option B: External Database (Recommended for production)

PostgreSQL runs on a dedicated server outside Kubernetes for better performance and easier backup management.

```
┌────────────────────────────────────┐     ┌───────────────────┐
│     Kubernetes Cluster (3 nodes)   │     │  Database Server   │
│                                    │     │                   │
│  All application workloads         │────▶│  PostgreSQL 16    │
│  (API, Frontend, Keycloak,         │     │  4 cores / 16 GB  │
│   MinIO, Spark Operator,           │     │  500 GB SSD       │
│   Harbor, Monitoring)              │     │                   │
│                                    │     └───────────────────┘
└────────────────────────────────────┘
```

---

## 11. Scaling Considerations

### When to Scale Up

| Indicator | Action |
|---|---|
| Spark jobs take too long | Add worker nodes, increase Spark executor memory/CPU |
| PostgreSQL slow queries | Increase DB server CPU/RAM, add read replicas |
| Multiple concurrent users | Add Orchestrator API replicas (horizontal scaling) |
| Storage running low | Expand PostgreSQL volume, add MinIO storage |

### Spark Job Resource Tuning

The Spark jobs are the most resource-intensive component. Current defaults:

```yaml
# Per Spark pod (driver & executor)
CPU:             100m request / 700m limit
Memory:          1 Gi
Memory Overhead: 512 Mi
Memory Limit:    3 Gi
```

For larger datasets, the client may need to increase these values. The Orchestrator API's `JobsConfig` allows runtime configuration via environment variables:

```bash
JOBS_MEMORY=2g          # Spark pod base memory
JOBS_MEMORY_LIMIT=6g    # Spark pod memory limit
JOBS_MEMORY_OVERHEAD=1g # JVM/Python overhead
```

---

## Appendix: Environment Variables Changes

### Variables to REMOVE (cloud-only)

```bash
# No longer needed — etcd is removed for single-tenant
ETCD_HOST=
ETCD_USER=
ETCD_PASS=

# No longer needed — replaced by MinIO
GCP_BUCKET=
GCP_IAMUSER=
GCP_PROJECT=
GCP_REGION=

# No longer needed — direct PostgreSQL connection
JOBS_DB_IAM_USER=
```

### Variables to ADD (on-premise)

```bash
# PostgreSQL direct connection (replaces etcd + CloudSQL)
QUARKUS_DATASOURCE_JDBC_URL=jdbc:postgresql://postgresql.blooquality.svc:5432/blooquality_db
QUARKUS_DATASOURCE_USERNAME=blooquality
QUARKUS_DATASOURCE_PASSWORD=<secure-password>

# MinIO configuration (replaces GCS)
MINIO_ENDPOINT=http://minio.blooquality.svc:9000
MINIO_ACCESS_KEY=blooquality
MINIO_SECRET_KEY=<secure-key>
MINIO_BUCKET=blooquality

# Keycloak (pointed to on-premise instance)
QUARKUS_OIDC_AUTH_SERVER_URL=https://keycloak.client-domain.local/realms/Blooquality

# Container registry (Harbor)
JOBS_PROFILING_IMAGE=harbor.client-domain.local/blooquality/profiling
JOBS_DIAGNOSIS_IMAGE=harbor.client-domain.local/blooquality/diagnosis
JOBS_REMEDIATION_IMAGE=harbor.client-domain.local/blooquality/remediation

# Disable YuniKorn (not needed for single tenant)
JOBS_USE_YUNIKORN=false

# Spark job env vars changes
# CONFIG_SOURCE=s3  (instead of gcs)
# ETCD_HOST removed from Spark pod env vars
# DB_IAM_USER removed from Spark pod env vars
# Direct PostgreSQL connection string passed instead
```

### Variables that STAY THE SAME

```bash
# RuleMaker internal URL (just different hostname)
QUARKUS_REST_CLIENT__BLOOQUALITY_RULEMAKER__URL=http://rulemaker.blooquality.svc:8080

# Job image tags (same versions, different registry)
JOBS_PROFILING_TAG=<version>
JOBS_REMEDIATION_TAG=<version>
JOBS_DIAGNOSIS_TAG=<version>

# Job resource config
JOBS_MEMORY=1g
JOBS_MEMORY_LIMIT=3g
JOBS_MEMORY_OVERHEAD=512m
```

---

## Summary: Minimum Order for Client

For a client to run Blooquality on-premise at the **minimum viable level**:

| Item | Specification |
|---|---|
| **Servers** | 3x physical/virtual machines (8 cores, 32 GB RAM, 200 GB SSD each) |
| **Database Storage** | 100 GB SSD (expandable, on the node or external NAS/SAN) |
| **Network** | 1 Gbps internal, HTTPS external access |
| **OS** | Ubuntu 22.04 LTS, RHEL 9, or Rocky Linux 9 |
| **Kubernetes** | K3s (lightweight) or RKE2 (enterprise) |
| **TLS Certificate** | Client-provided or Let's Encrypt |
| **DNS** | One domain/subdomain for external access (e.g., `blooquality.client.com`) |

**Total minimum hardware**: **24 CPU cores, 96 GB RAM, 600 GB SSD across 3 nodes**.

