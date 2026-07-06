# blooquality-api
Quarkus REST API (Java 21, virtual threads) for the blooquality platform. Handles multitenant data access, business entities (rules, sources, fields), Spark job orchestration, and proxying to external microservices.

> Spark job orchestration should eventually move to a dedicated microservice that owns the Kubernetes API interaction.

---

## Services

| Service | Path prefix | Backend |
|---|---|---|
| Diagnosis | `/findings` | Kubernetes Spark jobs |
| Remediation | `/plan` | Kubernetes Spark jobs |
| Rule Maker | internal | `RULE_SERVICE` (k8s DNS) |
| **Catalog** | `/catalog` | Cloud Run (`BLOOQUALITY_CATALOG_API_URL`) |

### Catalog service

Proxies the `blooquality-catalog` Cloud Run service, which manages external database connections, data exploration, metadata snapshots, field tracking, and table ingestion into the platform.

**Auth:** Cloud Run enforces IAM auth at the infrastructure level. The API handles this transparently via `GcpIdentityTokenService`, which fetches a GCP OIDC identity token from the GKE metadata server, caches it, and refreshes it automatically before the 1-hour expiry. An application-level `X-API-Key` header is also added on every request via `CatalogClientFilter`.

In local dev the metadata server is unreachable — the Bearer token is omitted and only `X-API-Key` is sent (catalog must have `CATALOG-API-KEY` configured to allow this).

**Endpoints:**

| Method | Path | Operation |
|---|---|---|
| POST | `/catalog/connections` | Connect to external source |
| DELETE | `/catalog/connections/{connectionId}` | Disconnect |
| GET | `/catalog/connections/{id}/schemas` | List schemas |
| GET | `/catalog/connections/{id}/schemas/{schema}/tables` | List tables |
| GET | `/catalog/connections/{id}/schemas/{schema}/tables/{table}/preview?limit=100` | Preview rows |
| GET | `/catalog/connections/{id}/schemas/{schema}/tables/{table}/scan` | Full scan |
| POST | `/catalog/connections/{id}/schemas/{schema}/snapshot` | Schema snapshot |
| POST | `/catalog/connections/{id}/schemas/{schema}/tables/{table}/tracking` | Field tracking |
| GET | `/catalog/connections/{id}/schemas/{schema}/audit` | Bloo audit |
| POST | `/catalog/imports` | Import table (async) |
| GET | `/catalog/imports/jobs/{jobId}` | Import job status |
| GET | `/catalog/registry` | List imported tables |
| PATCH | `/catalog/registry/{table}` | Update table status |

All catalog endpoints require roles `admin` or `subsidiary_user`.

---

## Dependencies
- Quarkus REST + RESTEasy Reactive
- Hibernate Validator
- Hibernate ORM (multitenant/DATABASE)
- Fabric8 Kubernetes client
- GCP Storage SDK
- MicroProfile REST Client

---

## Permissions
- **GCS bucket** — Storage Object Creator (for Spark notebook configs)
- **Kubernetes RBAC** — create `SparkApplication` manifests in `bloo-spark` namespace
- **etcd** — multitenant config provider (`ETCD_HOST`)
- **Workload Identity** — service account `blooquality@bloodev-proci.iam.gserviceaccount.com` must have `roles/run.invoker` on the catalog Cloud Run service to generate identity tokens

---

## Environment variables

| Variable | Description |
|---|---|
| `QUARKUS_OIDC_AUTH_SERVER_URL` | Keycloak auth server URL |
| `GCP_PROJECT` | GCP project ID |
| `GCP_BUCKET_NAME` | GCS bucket for Spark configs |
| `ETCD_HOST` | etcd cluster host |
| `RULE_SERVICE` | Rule Maker service URL |
| `BLOOQUALITY_CATALOG_API_URL` | Catalog Cloud Run URL |
| `BLOOQUALITY_CATALOG_API_KEY` | Catalog application-level API key |

