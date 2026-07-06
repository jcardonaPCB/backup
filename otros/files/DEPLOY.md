# Guía de despliegue — Fases 1 y 2

## Variables de entorno (ajustar antes de correr los comandos)

```bash
PROJECT_ID=bloodev-proci
REGION=us-central1
REPO=spark-token-platform
IMAGE=$REGION-docker.pkg.dev/$PROJECT_ID/$REPO/platform
JOB_NAME=spark-token-platform
SA=spark-token-sa@$PROJECT_ID.iam.gserviceaccount.com
BUCKET=tu-bucket-de-estado
CLOUDSQL_INSTANCE=bloodev-proci:us-central1:tu-instancia   # proyecto:region:instancia
DB_NAME=spark_tokens
DB_USER=token_engine
```

---

## Paso 0: Base de datos

### 0.1 Crear usuario y base de datos
```sql
-- Conectar como superusuario a la instancia Cloud SQL
CREATE DATABASE spark_tokens;
CREATE USER token_engine WITH PASSWORD 'TU_PASSWORD_SEGURO';
GRANT CONNECT ON DATABASE spark_tokens TO token_engine;
\c spark_tokens
GRANT USAGE ON SCHEMA public TO token_engine;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO token_engine;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO token_engine;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO token_engine;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO token_engine;
```

### 0.2 Aplicar migraciones
```bash
# Opción A: psql directo (Cloud SQL Auth Proxy corriendo localmente)
cloud_sql_proxy -instances=$CLOUDSQL_INSTANCE=tcp:5432 &
psql -h 127.0.0.1 -U token_engine -d spark_tokens \
     -f fase2/migrations/V1__initial_schema.sql
psql -h 127.0.0.1 -U token_engine -d spark_tokens \
     -f fase2/migrations/V2__idempotency_and_credits.sql

# Opción B: Flyway (si ya lo usan)
flyway -url=jdbc:postgresql://127.0.0.1:5432/spark_tokens \
       -user=token_engine -password=TU_PASSWORD \
       -locations=filesystem:fase2/migrations migrate
```

### 0.3 Registrar tenants iniciales
```sql
-- Ejecutar después de V1
INSERT INTO tenants (id, name, email) VALUES
    ('acme-corp',    'ACME Corporation',   'admin@acme.com'),
    ('data-team-mx', 'Data Team México',   'admin@datateam.mx'),
    ('tenant-99',    'Tenant 99',          'admin@tenant99.com');

-- Asignar plan inicial a cada tenant
INSERT INTO subscriptions (tenant_id, plan_id, starts_at) VALUES
    ('acme-corp',    'premium',  NOW()),
    ('data-team-mx', 'starter',  NOW()),
    ('tenant-99',    'free',     NOW());

-- Emitir créditos del mes actual
SELECT * FROM emit_monthly_credits();
```

---

## Paso 1: Service Account y permisos

```bash
gcloud iam service-accounts create spark-token-sa \
    --display-name="Spark Token Platform"

# Cloud Monitoring (métricas de Spark/cAdvisor)
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA" --role="roles/monitoring.viewer"

# GCS (leer/escribir CSVs de estado)
gcloud storage buckets add-iam-policy-binding gs://$BUCKET \
    --member="serviceAccount:$SA" --role="roles/storage.objectAdmin"

# GKE (leer pods y sus labels)
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA" --role="roles/container.clusterViewer"

# Cloud SQL (conexión via Auth Proxy)
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA" --role="roles/cloudsql.client"

# Cloud Run (para que Scheduler pueda disparar el job)
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA" --role="roles/run.invoker"
```

---

## Paso 2: Build y push de imagen

```bash
gcloud artifacts repositories create $REPO \
    --repository-format=docker --location=$REGION

gcloud auth configure-docker $REGION-docker.pkg.dev

docker build -t $IMAGE .
docker push $IMAGE
```

---

## Paso 3: Secrets en GCP Secret Manager

```bash
# Password de PostgreSQL
echo -n "TU_PASSWORD_SEGURO" | \
    gcloud secrets create spark-token-db-password \
        --data-file=- --replication-policy=automatic

# Dar acceso al SA
gcloud secrets add-iam-policy-binding spark-token-db-password \
    --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor"
```

---

## Paso 4: Crear el Cloud Run Job

```bash
gcloud run jobs create $JOB_NAME \
    --image=$IMAGE \
    --region=$REGION \
    --service-account=$SA \
    --add-cloudsql-instances=$CLOUDSQL_INSTANCE \
    --set-env-vars="\
GCP_PROJECT_ID=$PROJECT_ID,\
GCS_BUCKET=$BUCKET,\
K8S_NAMESPACE=bloo-spark,\
LOOKBACK_HOURS=4,\
CADVISOR_DELAY_MINUTES=65,\
TRACKER_INTERVAL_MIN=30,\
TOKEN_VALUE_USD=0.011,\
DB_HOST=/cloudsql/$CLOUDSQL_INSTANCE,\
DB_NAME=$DB_NAME,\
DB_USER=$DB_USER,\
CLOUDSQL_INSTANCE=$CLOUDSQL_INSTANCE" \
    --set-secrets="DB_PASSWORD=spark-token-db-password:latest" \
    --set-secrets="/root/.kube/config=gcp-tracker-kubeconfig:latest" \
    --max-retries=1 \
    --task-timeout=300

# Nota: DB_HOST usa el socket Unix del Cloud SQL Auth Proxy
# que Cloud Run inyecta automáticamente en /cloudsql/
```

---

## Paso 5: Cloud Scheduler — cada 30 minutos

```bash
gcloud scheduler jobs create http spark-token-platform-schedule \
    --location=$REGION \
    --schedule="*/30 * * * *" \
    --uri="https://$REGION-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/$PROJECT_ID/jobs/$JOB_NAME:run" \
    --http-method=POST \
    --oauth-service-account-email=$SA \
    --attempt-deadline=320s
```

---

## Paso 6: Cloud Scheduler — créditos mensuales

```bash
# El día 1 de cada mes a las 00:05 UTC
gcloud scheduler jobs create http spark-token-monthly-credits \
    --location=$REGION \
    --schedule="5 0 1 * *" \
    --uri="https://$REGION-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/$PROJECT_ID/jobs/$JOB_NAME:run" \
    --http-method=POST \
    --oauth-service-account-email=$SA \
    --attempt-deadline=120s
```

> Los créditos mensuales los emite `emit_monthly_credits()` en PostgreSQL.
> Para dispararlo desde el Cloud Run Job, crear un segundo entrypoint
> o pasar una variable de entorno `RUN_MODE=credits`.

---

## Paso 7: Grafana

### 7.1 Datasource PostgreSQL en Grafana
```
Host: 127.0.0.1:5432  (si Cloud SQL Auth Proxy corre como sidecar)
   o: IP_PRIVADA:5432  (si Grafana tiene acceso directo a la VPC)
Database: spark_tokens
User: token_engine
Password: TU_PASSWORD
TLS Mode: disable (dentro de VPC) o require (externo)
```

### 7.2 Variables del dashboard
En Settings → Variables:

| Variable | Query |
|---|---|
| `tenant_id` | `SELECT id FROM tenants WHERE is_active = TRUE ORDER BY id` |
| `period`    | `SELECT DISTINCT period_month::TEXT FROM tenant_monthly_balance ORDER BY 1 DESC` |

### 7.3 Importar queries
Copiar cada bloque de `fase2/grafana/grafana_queries.sql` en un panel nuevo.

---

## Paso 8: Calibración inicial

```bash
# Después de que el tracker haya corrido al menos 1 semana:
python -m fase1.calibration.calibrate_token_value \
    --target-margin 0.30 \
    --anchor-job-type etl \
    --anchor-tokens 5

# Aplicar el TOKEN_VALUE_USD recomendado:
gcloud run jobs update $JOB_NAME --region=$REGION \
    --update-env-vars TOKEN_VALUE_USD=<valor_del_script>
```

---

## SDK: lanzar jobs desde línea de comando

```bash
# Lanzar un job con labels de tenant inyectados
python -m fase1.sdk.spark_launcher \
    --manifest jobs/etl_ventas.yaml \
    --tenant-id acme-corp \
    --job-type etl \
    --job-name ventas-diarias-mx

# Dry run (muestra el YAML resultante sin aplicarlo)
python -m fase1.sdk.spark_launcher \
    --manifest jobs/mi_job.yaml \
    --tenant-id data-team-mx \
    --job-type training \
    --dry-run
```

---

## Estructura de archivos en GCS

```
gs://$BUCKET/
├── spark_tracker/
│   ├── processed_selectors.json   ← jobs ya procesados (deduplicación)
│   ├── cost_history.csv           ← OPEX + tenant_id + ledger_written
│   └── orphan_jobs.csv            ← jobs sin tenant_id (auditoría)
└── cloudsql_tracker/
    ├── last_run.json
    └── cost_history.csv
```

---

## Verificación rápida post-despliegue

```bash
# 1. Ejecutar el job manualmente
gcloud run jobs execute $JOB_NAME --region=$REGION --wait

# 2. Ver logs
gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=$JOB_NAME" \
    --limit=50 --format="value(textPayload)"

# 3. Verificar CSV en GCS
gsutil cat gs://$BUCKET/spark_tracker/cost_history.csv | head -5

# 4. Verificar ledger en PG
psql -h 127.0.0.1 -U token_engine -d spark_tokens \
     -c "SELECT * FROM current_tenant_balance;"
```
