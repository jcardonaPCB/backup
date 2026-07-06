# Blooquality bloo-test — Local K8s Environment

A local Kubernetes environment built on **k3d** (K3s in Docker) that simulates the production GKE cluster. Use it to validate all Blooquality services before releasing to production — without cloud costs or risk.

---

## What this is

This environment creates a 2-node K3s cluster inside Docker and deploys:

| Service | Type | Ports (host) |
|---------|------|-------------|
| blooquality-api-j | Quarkus REST API | 8081 (REST), 9000 (metrics) |
| blooquality-catalog | Python Flask (rulemaker) | 8082 |
| Keycloak 26 | OIDC provider | 18080 |
| PostgreSQL 16 | Database (bitnami) | internal only |
| etcd | Tenant config store (bitnami) | internal only |
| Spark Operator | Kubeflow operator for SparkApplication CRDs | — |
| Cloud SQL Auth Proxy | TCP proxy to GCP Cloud SQL (`bloodev-proci:us-east1:bloo-dev`) | internal only |
| Local registry | registry.localhost:5000 | 5000 |

Spark jobs (profiling, diagnosis, remediation) run as **SparkApplication** CRDs — the same mechanism used in production GKE. The API submits them dynamically; you can also submit test runs manually with `make submit-diagnosis`.

**GCP credentials** are real — the environment uses Application Default Credentials (ADC) from `gcloud auth application-default login` for GCS access and Cloud SQL connectivity. The database is Cloud SQL (`bloodev-proci:us-east1:bloo-dev`), proxied in-cluster via the `cloudsql-proxy` pod.

**Images** can be loaded two ways — pick one per service:

| Method | Command | When to use |
|--------|---------|-------------|
| Pull from Artifact Registry | `make pull-diagnosis` | Use the same image that runs in dev/prod GKE (tags from `bloo-gitops`) |
| Build from source | `make build-diagnosis` | Testing local code changes before pushing |

Both methods use `k3d image import` to load the image into the cluster — no registry push needed.

---

## Prerequisites

Install these tools before running `make setup`:

| Tool | Min Version | Install |
|------|-------------|---------|
| Docker | 20.10+ | Docker Desktop (Mac/Win) or `sudo dnf install moby-engine` (Linux) |
| k3d | 5.7+ | `curl -s https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh \| bash` |
| kubectl | 1.28+ | https://kubernetes.io/docs/tasks/tools/ |
| Helm | 3.12+ | `curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 \| bash` |
| gcloud CLI | any | https://cloud.google.com/sdk/docs/install (required for ADC) |

> **Linux note:** After installing Docker, add your user to the `docker` group: `sudo usermod -aG docker $USER`. Log out/in for the change to take effect. If you can't log out, prefix commands with `sg docker -c "..."`.

> **Windows / WSL2 note:** Docker Desktop must use the **WSL2 backend** (Docker Desktop → Settings → General → "Use the WSL 2 based engine"). Set the memory limit to at least **16 GB** (Settings → Resources → Memory). All commands below are run in a WSL2 terminal (Ubuntu or similar), not PowerShell.

Verify everything is installed:
```bash
docker version && k3d version && kubectl version --client && helm version
```

---

## Quick Start

### 1. Authenticate with GCP

All Spark jobs use **Application Default Credentials (ADC)**. Run once before setup:

```bash
gcloud auth application-default login
```

This creates `~/.config/gcloud/application_default_credentials.json`. The setup scripts mount this file into the cluster as the `gcp-sa-key` secret.

### 2. Configure secrets

```bash
cd blootest
cp .env.test.example .env.test
```

Open `.env.test` and fill in **all required values** (see inline comments). The most important ones:

```bash
POSTGRES_PASSWORD=your_strong_password
KEYCLOAK_ADMIN_PASSWORD=your_admin_password
SANDBOX_JWT_SECRET=$(openssl rand -base64 32)
GCP_PROJECT=bloodev-proci
GCP_REGION=us-east1
GCP_BUCKET_NAME=internal-infrab
```

### 3. Run setup (~8–12 min on first run)

```bash
make setup
```

This does everything: creates the k3d cluster, deploys infrastructure, deploys services, and runs smoke tests.

After setup, load service images using one of:

```bash
make pull        # pull all images from Artifact Registry (gitops dev tags) — recommended
make build       # build all images from local source — requires service repos cloned alongside
```

### 4. Verify

```bash
make status
```

Expected output: all pods `Running`.

```bash
make smoke-test
```

Expected output: `All smoke tests passed.`

### 5. Access services

| Service | URL |
|---------|-----|
| blooquality-api | http://localhost:8081 |
| API health | http://localhost:8081/q/health |
| API Swagger | http://localhost:8081/q/swagger-ui |
| Catalog | http://localhost:8082 |
| Keycloak admin | http://localhost:18080 |
| Keycloak realm | http://localhost:18080/realms/BlooDev |
| API metrics | http://localhost:9000/q/metrics |

---

## Daily Workflow

### Check status

```bash
make status      # pods, services, recent warnings
make logs        # tail all service logs
make logs-api    # tail API logs only
```

### Sync images from Artifact Registry

Pull the exact image versions currently deployed in the dev GKE environment. Tags are read automatically from `bloo-gitops/services/*/values-dev.yaml`.

```bash
make pull-diagnosis    # most common — sync diagnosis Spark image
make pull-spark        # diagnosis + profiling + remediation
make pull              # all 5 services (api, catalog, spark jobs)
```

After pulling the API or catalog, redeploy to pick up the new image:

```bash
make pull-api     && make deploy-api
make pull-catalog && make deploy-catalog
```

### Build from source

After changing code locally, rebuild and reload into k3d:

```bash
make build-api && make restart-api
make build-catalog && make restart-catalog
make build-diagnosis   # then: make submit-diagnosis
```

```bash
make build   # all 5 services
```

Requires the service repos to be cloned alongside `blootest` (e.g. `../blooquality-diagnosis/`).

### Submit a Spark job manually

```bash
make submit-diagnosis   # runs diagnosis for the configured tenant
make submit-profiling
make submit-remediation
```

Watch the job:
```bash
kubectl get sparkapplication -n bloo-test -w
kubectl logs -n bloo-test -l spark-role=driver -f
```

### Open a database shell

```bash
make shell-db    # opens psql → blooquality database
```

### Inspect etcd keys

```bash
make etcdctl CMD="get /blooquality --prefix --keys-only"
```

---

## Submitting a Diagnosis Job

The diagnosis job evaluates data quality rules against a tenant's database. It reads rule configuration from GCS and writes results to `bq_results.diagnosis`, `bq_results.d_control`, and `bq_results.failed_records_audit`.

### Prerequisites

1. **Cluster running** — `make status` shows all pods `Running`
2. **Cloud SQL Proxy running** — the proxy pod must be `Running` in `bloo-test`
3. **etcd key present** for the target tenant (see below)
4. **GCS config file exists** for the tenant at the expected path
5. **Diagnosis image built** — `make build-diagnosis`

### Step 1 — Write the etcd key for the tenant

The diagnosis job reads DB connection details from etcd at `/blooquality/config_db/{tenant}`.

```bash
ETCD_POD=$(kubectl get pod -n bloo-test -l app.kubernetes.io/name=etcd \
  -o jsonpath='{.items[0].metadata.name}')

# Replace values as needed for the target tenant
kubectl exec -n bloo-test "$ETCD_POD" -- \
  etcdctl --endpoints=http://localhost:2379 put \
  /blooquality/config_db/dev4 \
  '{"host":"cloudsql-proxy.bloo-test.svc.cluster.local","user":"bc-back","pass":"<DB_PASSWORD>","name":"blooquality-dev4","port":5432}'

# Verify
kubectl exec -n bloo-test "$ETCD_POD" -- \
  etcdctl --endpoints=http://localhost:2379 get /blooquality/config_db/dev4
```

The `host` must always be `cloudsql-proxy.bloo-test.svc.cluster.local` — the Cloud SQL Auth Proxy running inside the cluster.

### Step 2 — Edit the manifest

Edit [manifests/spark-jobs/diagnosis-spark-app.yaml](manifests/spark-jobs/diagnosis-spark-app.yaml) and set:

```yaml
arguments:
  - "--tenant"
  - "dev4"                         # ← target tenant name (must match the etcd key)
  - "--path"
  - "gs://internal-infrab/quality/spark-args/<uuid>_<tenant>.json"  # ← GCS config file
```

No other changes are needed — the manifest already has the correct `ETCD_HOST`, `ETCD_PORT`, `CONFIG_SOURCE`, and GCP environment variables.

### Step 3 — Load the image

Choose one:

**Option A — Pull from Artifact Registry (recommended)**

Uses the same image currently deployed in the dev GKE environment. Tag is read from `bloo-gitops/services/blooquality-api/values-dev.yaml` (`JOBS_DIAGNOSIS_TAG`).

```bash
make pull-diagnosis
```

**Option B — Build from source**

Builds from `../blooquality-diagnosis/`. Requires the source repo to be cloned alongside `blootest`.

```bash
make build-diagnosis
```

Both options load the image into k3d as `registry.localhost:5000/blooquality-diagnosis:test` via `k3d image import`. The manifest uses `imagePullPolicy: IfNotPresent` so no registry pull happens at runtime.

### Step 4 — Delete any previous run and submit

SparkApplications are not re-applied in-place; delete first if one already exists:

```bash
kubectl delete sparkapplication blooquality-diagnosis-test -n bloo-test --ignore-not-found
kubectl apply -f manifests/spark-jobs/diagnosis-spark-app.yaml -n bloo-test
```

Or use the Makefile target:

```bash
make submit-diagnosis
```

### Step 5 — Monitor

```bash
# Watch state transitions: SUBMITTED → RUNNING → COMPLETED / FAILED
kubectl get sparkapplication blooquality-diagnosis-test -n bloo-test -w

# Stream driver logs
kubectl logs -n bloo-test -l spark-role=driver -f

# Check executor logs (separate pod)
kubectl logs -n bloo-test -l spark-role=executor -f
```

A successful run ends with:

```
Job completed successfully - all checks executed
```

State will show `COMPLETED`.

### Step 6 — Verify results

Connect to Cloud SQL directly (requires Cloud SQL Auth Proxy or `gcloud sql connect`):

```bash
# Via the in-cluster proxy (port-forward it first):
kubectl port-forward -n bloo-test svc/cloudsql-proxy 5433:5432 &

psql -h 127.0.0.1 -p 5433 -U bc-back -d blooquality-dev4 \
  -c "SELECT run_id, source_name, status, created_at FROM bq_results.diagnosis ORDER BY created_at DESC LIMIT 10;"
```

### Environment variable reference

The manifest injects these variables into driver and executor pods:

| Variable | Value | Purpose |
|----------|-------|---------|
| `ETCD_HOST` | `etcd.bloo-test.svc.cluster.local` | etcd hostname (plain, no `http://`) |
| `ETCD_PORT` | `2379` | Explicit port — overrides K8s auto-injected `tcp://...` value |
| `CONFIG_SOURCE` | `gcs` | Activates GCS config provider |
| `PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION` | `python` | Required — `etcd3` uses old protobuf-generated code incompatible with `protobuf>=4` |
| `GOOGLE_CLOUD_PROJECT` | `bloodev-proci` | Required for `storage.Client()` — ADC credentials don't embed a project |
| `GOOGLE_APPLICATION_CREDENTIALS` | `/etc/gcp/sa.json` | Mounted from `gcp-sa-key` secret (contains ADC JSON) |

> **Important:** Do **not** set `ETCD_USER` or `ETCD_PASS` — even empty strings cause the `etcd3` client to attempt authentication and fail if etcd has no auth configured.

---

## Service Topology

```
                        ┌──────────────────────────────────────────┐
                        │             bloo-test (k3d)               │
                        │                                           │
  localhost:8081 ──────►│  blooquality-api  :8080                   │
  localhost:9000 ──────►│    (Quarkus/Java)  :9000                  │
                        │        │   │   │                          │
                        │        │   │   └──► catalog:8080          │◄── localhost:8082
                        │        │   │         (Flask/PY)           │
                        │        │   └──► etcd:2379                 │
                        │        │         (tenant config store)    │
                        │        └──► postgresql:5432               │
                        │              (metadata DB / bitnami)      │
                        │                                           │
                        │  spark-operator                           │
                        │        ↓ (creates pods)                   │
                        │  SparkApplication CRDs:                   │
                        │    profiling / diagnosis / remediation    │
                        │        │                                  │
                        │        ├──► etcd:2379  (DB config)        │
                        │        ├──► cloudsql-proxy:5432 ──────────┼──► GCP Cloud SQL
                        │        └──► GCS  (real GCP)               │    bloodev-proci
                        │                                           │    us-east1:bloo-dev
                        │  cloudsql-proxy                           │
                        │    (cloud-sql-connectors/cloud-sql-proxy) │
                        │                                           │
  localhost:18080 ──────►│  keycloak:18080                           │
                        │    (OIDC / BlooDev realm)                 │
                        └──────────────────────────────────────────┘
```

---

## Make Targets Reference

| Target | Description |
|--------|-------------|
| `make help` | Show all available targets |
| `make setup` | Bootstrap the full cluster (first-time, ~10 min) |
| `make teardown` | Destroy the k3d cluster |
| **Pull from Artifact Registry** | |
| `make pull` | Pull ALL images from AR (tags from bloo-gitops/values-dev.yaml) |
| `make pull-spark` | Pull diagnosis + profiling + remediation |
| `make pull-diagnosis` | Pull diagnosis Spark image |
| `make pull-profiling` | Pull profiling Spark image |
| `make pull-remediation` | Pull remediation Spark image |
| `make pull-api` | Pull blooquality-api image |
| `make pull-catalog` | Pull blooquality-catalog (rulemaker) image |
| **Build from source** | |
| `make build` | Build ALL service images from source |
| `make build-api` | Build blooquality-api image |
| `make build-catalog` | Build catalog image |
| `make build-profiling` | Build profiling Spark image |
| `make build-diagnosis` | Build diagnosis Spark image |
| `make build-remediation` | Build remediation Spark image |
| **Deploy** | |
| `make deploy-api` | Redeploy API (helm upgrade) |
| `make deploy-catalog` | Redeploy catalog |
| `make restart-api` | Rolling restart of API pod |
| `make restart-catalog` | Rolling restart of catalog pod |
| **Spark jobs** | |
| `make submit-profiling` | Submit test profiling Spark job |
| `make submit-diagnosis` | Submit test diagnosis Spark job |
| `make submit-remediation` | Submit test remediation Spark job |
| **Observability** | |
| `make status` | Show pods, services, events |
| `make logs` | Tail all service logs |
| `make logs-api` | Tail API logs |
| `make logs-catalog` | Tail catalog logs |
| `make port-forward` | Forward ports to localhost (fallback) |
| `make smoke-test` | HTTP smoke tests against all services |
| **Utilities** | |
| `make shell-api` | Shell into the API pod |
| `make shell-db` | psql session to PostgreSQL |
| `make etcdctl CMD="..."` | Run etcdctl inside etcd pod |

---

## Teardown

```bash
make teardown
```

Type `yes` when prompted. This destroys the cluster and all data. Re-run `make setup` to start fresh.

---

## File Structure

```
blootest/
├── Makefile                        # Single entry point for all operations
├── k3d-config.yaml                 # k3d cluster definition
├── .env.test.example               # Annotated secrets template
├── .env.test                       # Your local secrets (gitignored)
├── helm/
│   ├── postgresql-values.yaml      # bitnami/postgresql overrides
│   ├── etcd-values.yaml            # bitnami/etcd overrides
│   ├── keycloak-values.yaml        # bitnami/keycloak overrides
│   └── spark-operator-values.yaml  # kubeflow spark-operator overrides
├── manifests/
│   ├── namespace.yaml              # bloo-test namespace
│   ├── keycloak-realm-configmap.yaml # BlooDev realm JSON for Keycloak
│   ├── spark-rbac.yaml             # Spark driver ServiceAccount + RBAC
│   ├── catalog/
│   │   ├── deployment.yaml         # catalog Deployment + ConfigMap
│   │   └── service.yaml            # catalog Service (NodePort)
│   └── spark-jobs/
│       ├── profiling-spark-app.yaml   # Test SparkApplication for profiling
│       ├── diagnosis-spark-app.yaml   # Test SparkApplication for diagnosis
│       └── remediation-spark-app.yaml # Test SparkApplication for remediation
├── values-test/
│   └── api-values-test.yaml        # blooquality-api Helm values for test
└── scripts/
    ├── setup.sh                    # Full cluster bootstrap (called by make setup)
    ├── teardown.sh                 # Destroy cluster
    ├── build-images.sh             # Build images from source + k3d image import
    ├── pull-images.sh              # Pull images from Artifact Registry (gitops tags) + k3d image import
    ├── etcd-init.sh                # Populate etcd tenant config keys
    └── port-forward.sh             # kubectl port-forward fallback
```

The `pull-images.sh` script reads image tags from `../bloo-gitops/services/*/values-dev.yaml`. Override with `GITOPS_DIR=/path/to/bloo-gitops make pull-diagnosis` if the repo is in a non-standard location.

---

## Troubleshooting FAQ

### `ImagePullBackOff` on a service pod

The image is not loaded in the k3d nodes. All manifests use `imagePullPolicy: IfNotPresent` — the image must be present in k3d containerd before the pod starts.

```bash
# Load the image (pick one):
make pull-api        # pull from Artifact Registry
make build-api       # build from local source

# Then restart the deployment:
make restart-api
```

For Spark jobs, delete the old SparkApplication and resubmit after loading the image:

```bash
make pull-diagnosis
kubectl delete sparkapplication blooquality-diagnosis-test -n bloo-test --ignore-not-found
make submit-diagnosis
```

### Keycloak pod stuck in `CrashLoopBackOff`

Usually PostgreSQL isn't ready yet or the admin password is wrong.

```bash
kubectl logs -n bloo-test -l app.kubernetes.io/name=keycloak --tail=50
# Look for: "Failed to obtain JDBC Connection" → wait for postgres
# Look for: "Invalid admin credentials" → check KEYCLOAK_ADMIN_PASSWORD in .env.test
```

### `etcd connection refused` in API logs

```bash
kubectl get pod -n bloo-test -l app.kubernetes.io/name=etcd
# If not running: helm status etcd -n bloo-test
# Re-init etcd: bash scripts/etcd-init.sh
```

### Spark driver pod stuck in `Pending`

Not enough CPU/memory for the driver pod.

```bash
kubectl describe pod -n bloo-test -l spark-role=driver
# Look for: "Insufficient memory" → reduce SPARK_DRIVER_MEMORY in .env.test
# Then re-apply: kubectl delete sparkapplication --all -n bloo-test
```

### API pod `OOMKilled`

The JVM is using too much memory. Check resource limits.

```bash
kubectl top pod -n bloo-test   # requires metrics-server (not installed by default)
# Or increase limits in values-test/api-values-test.yaml → resources.limits.memory
make deploy-api
```

### `kubectl: context k3d-blooquality-test not found`

The kubeconfig isn't updated after cluster creation.

```bash
k3d kubeconfig merge blooquality-test --kubeconfig-switch-context
kubectl config use-context k3d-blooquality-test
```

### Port 8081 / 18080 already in use on host

Another process is using the port.

```bash
# Windows (WSL2):
netstat -ano | findstr :8081
# Kill the process or change the port in k3d-config.yaml + Makefile
```

### `helm: chart not found` for spark-operator

```bash
helm repo add spark-operator https://kubeflow.github.io/spark-operator
helm repo update
```

### Diagnosis job: `TypeError: Descriptors cannot be created directly`

The `etcd3` library uses old protobuf-generated code incompatible with `protobuf >= 4.x`. The fix is already applied in the manifest — ensure this env var is set on both driver and executor:

```yaml
- name: PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION
  value: "python"
```

### Diagnosis job: `validation error for AppSettings — etcd_port — value is not a valid integer`

Kubernetes automatically injects `ETCD_PORT=tcp://10.x.x.x:2379` for any service named `etcd`. This breaks the Pydantic `int` field. The fix is to override it explicitly in the manifest:

```yaml
- name: ETCD_PORT
  value: "2379"
```

### Diagnosis job: `etcdserver: authentication is not enabled`

The etcd cluster has no auth configured, but the app tried to authenticate. This happens when `ETCD_USER` or `ETCD_PASS` is set to an empty string — Pydantic treats `""` as non-None. **Remove those env vars entirely** from the manifest (do not set them to empty strings).

### Diagnosis job: `Project was not passed and could not be determined from the environment`

`storage.Client()` can't detect the GCP project. ADC credentials of type `authorized_user` (from `gcloud auth application-default login`) don't embed a project, and there is no GCE metadata server inside k3d. Fix: ensure this env var is set on both driver and executor:

```yaml
- name: GOOGLE_CLOUD_PROJECT
  value: "bloodev-proci"
```

### Diagnosis job: `connection refused` to database

The Cloud SQL Auth Proxy pod may not be running. Check:

```bash
kubectl get pod -n bloo-test -l app=cloudsql-proxy
kubectl logs -n bloo-test -l app=cloudsql-proxy
```

If the proxy pod is missing, re-apply its deployment:

```bash
kubectl apply -f manifests/cloudsql-proxy.yaml -n bloo-test
kubectl wait pod -n bloo-test -l app=cloudsql-proxy --for=condition=Ready --timeout=60s
```

Also verify the etcd key `host` is `cloudsql-proxy.bloo-test.svc.cluster.local` (not `127.0.0.1` or `host.k3d.internal`).

### Diagnosis job: `SparkApplication stuck in SUBMITTED state`

The Spark Operator may not be watching the `bloo-test` namespace. Check:

```bash
kubectl logs -n bloo-test -l app.kubernetes.io/name=spark-operator --tail=20
```

If you see `watching namespaces: [default]`, upgrade the operator:

```bash
helm upgrade spark-operator spark-operator/spark-operator \
  -n bloo-test \
  --set "spark.jobNamespaces={bloo-test}" \
  --reuse-values
kubectl rollout restart deployment/spark-operator -n bloo-test
```

### `ImagePullBackOff` on Spark driver/executor

The Spark image is not present in k3d containerd. Use `make pull-diagnosis` or `make build-diagnosis` to load it, then resubmit:

```bash
make pull-diagnosis   # or: make build-diagnosis
kubectl delete sparkapplication blooquality-diagnosis-test -n bloo-test --ignore-not-found
make submit-diagnosis
```

`imagePullPolicy: IfNotPresent` on the manifests means the image must be pre-loaded via `k3d image import` — Kubernetes will not attempt a registry pull at runtime.

---

## Getting a test JWT token

Use the Keycloak `password` grant to get a token for testing API endpoints:

```bash
curl -s -X POST http://localhost:18080/realms/BlooDev/protocol/openid-connect/token \
  -d "grant_type=password" \
  -d "client_id=blooquality" \
  -d "client_secret=blooquality-secret" \
  -d "username=admin" \
  -d "password=admin" \
  | python3 -m json.tool
```

Copy the `access_token` and use it as a Bearer token:

```bash
curl -H "Authorization: Bearer <access_token>" http://localhost:8081/your-endpoint
```

---

## End-to-end test sequence

1. Get JWT (see above)
2. Import a data source via the API catalog endpoint
3. Trigger a profiling job: `make submit-profiling`
4. Wait for job completion: `kubectl get sparkapplication -n bloo-test -w`
5. Trigger diagnosis (see [Submitting a Diagnosis Job](#submitting-a-diagnosis-job) for full setup):
   ```bash
   # Write etcd key for the tenant if not already present (see diagnosis section)
   make submit-diagnosis
   kubectl get sparkapplication blooquality-diagnosis-test -n bloo-test -w
   ```
6. Check diagnosis results via the Cloud SQL proxy:
   ```bash
   kubectl port-forward -n bloo-test svc/cloudsql-proxy 5433:5432 &
   psql -h 127.0.0.1 -p 5433 -U bc-back -d blooquality-dev4 \
     -c "SELECT run_id, source_name, status FROM bq_results.diagnosis ORDER BY created_at DESC LIMIT 5;"
   ```
7. Trigger remediation: `make submit-remediation`
8. Verify GCS output: check `gs://$GCP_BUCKET_NAME/quality/process-output/` in GCP Console
