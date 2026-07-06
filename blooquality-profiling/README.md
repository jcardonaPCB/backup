# Blooquality Profiling

Perfilador de datos alineado con **DAMA-DMBOK2 Chapter 13**. Evalúa automáticamente 5 de las 8 dimensiones de calidad de datos por columna, sin configuración manual. Las 2 dimensiones restantes (Consistency e Integrity) se activan mediante archivos YAML de reglas de negocio.

---

## Arquitectura

El perfilado se ejecuta en **3 capas** sobre cada tabla fuente:

```
┌─────────────────────────────────────────────────────────┐
│  Tabla fuente (PostgreSQL)                              │
└───────────────────────┬─────────────────────────────────┘
                        │ JDBC
          ┌─────────────▼─────────────┐
          │      PySpark DataFrame    │
          └──────┬──────┬──────┬──────┘
                 │      │      │
     ┌───────────▼──┐ ┌─▼────────────┐ ┌▼─────────────────┐
     │  Capa 1       │ │  Capa 2      │ │  Capa 3          │
     │  PySpark      │ │  Cuallee     │ │  SodaCore        │
     │  nativo       │ │              │ │                  │
     │  Estadísticos │ │  Checks      │ │  SodaCL YAML     │
     │  por columna  │ │  automáticos │ │  Reglas negocio  │
     │  (Pasadas 1–6)│ │  sin config  │ │  + Integrity     │
     └───────┬───────┘ └──────┬───────┘ └────────┬─────────┘
             │                │                   │
             └────────────────▼───────────────────┘
                              │
              ┌───────────────▼──────────────────┐
              │  PostgreSQL — bq_results          │
              │  ├── p_control                    │
              │  └── profiling_results            │
              └──────────────────────────────────┘
```

---

## Dependencias

| Librería | Versión | Rol |
|---|---|---|
| `pyspark` | 3.5.7 | Motor de cómputo distribuido. Ejecuta las 6 pasadas de estadísticos y coordina Cuallee |
| `cuallee` | ≥ 0.9.0 | Librería de checks de calidad de datos sobre DataFrames Spark. Calcula Completeness, Uniqueness y Timeliness automáticamente para cada columna |
| `soda-core-spark-df` | ≥ 3.5.0 | Motor de reglas de negocio declarativas (SodaCL). Cubre Consistency e Integrity referencial vía YAML |
| `etcd3` | 0.12.0 | Lectura de credenciales de BD desde el cluster Kubernetes (etcd key-value store) |
| `injector` | ≥ 0.22.0 | Inyección de dependencias (DI container) |
| `loguru` | ≥ 0.7.3 | Logging estructurado |
| `pydantic-settings` | ≥ 2.11.0 | Validación de configuración y settings |
| `pyarrow` | ≥ 22.0.0 | Serialización columnar eficiente entre PySpark y Python |
| `pandas` | ≥ 2.0.0 | Dependencia transitiva de Cuallee/SodaCore |

**JARs Java requeridos** (en `deps/jars/`):

| JAR | Rol |
|---|---|
| `postgresql-42.x.jar` | Driver JDBC para PostgreSQL |
| `postgres-socket-factory-1.x.jar` | Conector Cloud SQL con autenticación IAM |

> Java 17 debe estar instalado en el sistema. PySpark requiere JDK, no JRE.

---

## Reglas DAMA ejecutadas por capa

### Capa 1 — PySpark nativo: estadísticos descriptivos

Se ejecutan **6 pasadas batch** sobre el DataFrame. Cada pasada evalúa todas las columnas del mismo tipo en una sola acción Spark para minimizar shuffles.

#### Pasada 1 — Conteo de nulos (todas las columnas)

```python
F.count(F.when(F.isnull(col), 1)).alias(col)
```

Cuenta cuántos valores `NULL` tiene cada columna. Base del cálculo de `dama_completeness`.

#### Pasada 2 — Valores distintos (todas las columnas)

```python
F.countDistinct(col).alias(col)
```

Cuenta cuántos valores únicos tiene cada columna, excluyendo `NULL`. Base del cálculo de `dama_uniqueness`.

#### Pasada 3 — Estadísticos numéricos (batch, solo columnas numéricas)

Para cada columna numérica (`int`, `bigint`, `float`, `double`, `decimal`):

```python
F.min(F.col(c).cast("double"))          # mínimo
F.max(F.col(c).cast("double"))          # máximo
F.avg(F.col(c).cast("double"))          # media aritmética
F.stddev(F.col(c).cast("double"))       # desviación estándar poblacional
F.sum(F.col(c).cast("double"))          # suma total
F.percentile_approx(F.col(c).cast("double"), 0.25)   # Q1 (P25)
F.percentile_approx(F.col(c).cast("double"), 0.50)   # mediana (P50)
F.percentile_approx(F.col(c).cast("double"), 0.75)   # Q3 (P75)
# Solo float/double:
F.count(F.when(F.isnan(c), 1))          # conteo de NaN (distinto de NULL)
```

> `NaN` (Not a Number) es diferente a `NULL`. NaN representa un cálculo inválido (`0.0/0.0`, `sqrt(-1)`) y es señal de corrupción en el proceso que generó los datos.

#### Pasada 4 — Rango + percentiles de fechas (batch, solo columnas date/timestamp)

```python
F.min(col)                                              # fecha mínima
F.max(col)                                              # fecha máxima
F.percentile_approx(F.col(col).cast("long"), 0.25)     # Q1 en epoch (para Tukey)
F.percentile_approx(F.col(col).cast("long"), 0.75)     # Q3 en epoch (para Tukey)
```

Las columnas `date`/`timestamp` se castean a `long` (segundos desde epoch) para poder aplicar el método de Tukey en la Pasada 6.

#### Pasada 5 — Longitud de strings (batch, solo columnas string)

```python
F.min(F.length(col))                         # longitud mínima en caracteres
F.max(F.length(col))                         # longitud máxima en caracteres
F.count(F.when(F.length(col) == 0, 1))       # conteo de strings vacíos ("")
```

#### Pasada 6 — Outliers Tukey (batch, columnas numéricas y de fecha)

Un valor es **outlier** si cae fuera del rango `[Q1 − 1.5×IQR, Q3 + 1.5×IQR]` (método de Tukey). Base del cálculo de `dama_reasonability`.

**Columnas numéricas** — usando Q1/Q3 de la Pasada 3:

```python
iqr   = Q3 - Q1
lower = Q1 - 1.5 * iqr
upper = Q3 + 1.5 * iqr

F.count(F.when(
    (F.col(c).cast("double") < lower) | (F.col(c).cast("double") > upper), 1
))
```

**Columnas date/timestamp** — usando Q1/Q3 en epoch (Pasada 4) para detectar fechas anómalas en **datos persistentes**:

```python
iqr   = Q3_epoch - Q1_epoch
lower = Q1_epoch - 1.5 * iqr
upper = Q3_epoch + 1.5 * iqr

F.count(F.when(
    (F.col(c).cast("long") < lower) | (F.col(c).cast("long") > upper), 1
))
```

Una fecha es outlier si es estadísticamente anómala respecto a la distribución temporal de la columna. Útil para detectar registros con fechas erróneas (año 1900, fechas futuras lejanas) en tablas de referencia o históricas.

---

### Capa 2 — Cuallee: checks automáticos DAMA

Se ejecutan automáticamente sobre **todas las columnas** sin configuración manual. El resultado es un `pass_rate` entre 0.0 y 1.0.

#### `is_complete(col)` → `dama_completeness`

```python
check.is_complete(col_name)
```

Proporción de valores no-nulos: `(row_count - null_count) / row_count`.

- `1.0` = ningún NULL en la columna
- `0.0` = todos los valores son NULL

**Aplica a:** todas las columnas.

#### `is_unique(col)` → `dama_uniqueness`

```python
check.is_unique(col_name)
```

Proporción de registros sin duplicados: `(distinct_count / row_count)`.

- `1.0` = todos los valores son únicos (ningún duplicado)
- `0.0` = todos los valores están duplicados

**Aplica a:** todas las columnas.

#### `is_fresh(col, timedelta(hours=TIMEDELTA))` → `dama_timeliness`

```python
check.is_fresh(col_name, timedelta(hours=TIMEDELTA_HOURS))
```

Proporción de valores con antigüedad menor al umbral configurado desde el momento de ejecución. Validación para **datos no persistentes** (transaccionales, eventos, registros recientes).

- `1.0` = todos los valores son recientes (dentro del umbral)
- `0.0` = todos los valores están desactualizados

**Aplica a:** columnas `date` y `timestamp` únicamente.

**Configurable via variable de entorno:**

```env
TIMEDELTA=48   # horas. Default: 48h
```

El umbral también puede sobrescribirse por tabla en el YAML de SodaCore con `freshness(col) < Xh`.

---

### Capa 3 — SodaCore: reglas de negocio YAML

Busca automáticamente un archivo YAML en `checks/{schema}_{tabla}.yml`. Si no existe, ejecuta un fallback mínimo de `row_count > 0`.

Los resultados de SodaCore se almacenan en `p_control` (`soda_checks_passed` / `soda_checks_total`). La columna `dama_consistency` de `profiling_results` queda `NULL` por defecto y debe llenarse manualmente con lógica custom según las reglas del YAML.

#### Checks disponibles en SodaCL

| Check SodaCL | Dimensión DAMA | Ejemplo |
|---|---|---|
| `missing_count(col) = 0` | Completeness | Campo obligatorio sin nulls |
| `missing_percent(col) < 1%` | Completeness | Tolerancia de nulls |
| `duplicate_count(col) = 0` | Uniqueness | Llave sin duplicados |
| `min(col) >= 0` | Validity | Rango numérico válido |
| `invalid_count(col) = 0` con `valid values` | Validity | Dominio de valores |
| `invalid_count(col) = 0` con `valid format: email` | Validity | Formato regex |
| `freshness(col) < 24h` | Timeliness | Umbral personalizado |
| `values in (col) must exist in tabla (id)` | Integrity | Integridad referencial |
| `anomaly score for row_count < default` | Reasonability | Detección de anomalías ML |
| `row_count > 0` | — | Baseline mínimo |

El template completo está en [`checks/_template.yml`](checks/_template.yml).

**Convención de nombre:**

```
checks/{schema}_{tabla}.yml

# Ejemplo: tabla public.orders
checks/public_orders.yml
```

---

### Cálculo de dimensiones DAMA por tipo de columna

| Dimensión | String | Int / Bigint | Float / Double | Date / Timestamp | Fuente |
|---|---|---|---|---|---|
| **Completeness** | ✅ | ✅ | ✅ | ✅ | Cuallee `is_complete` |
| **Uniqueness** | ✅ | ✅ | ✅ | ✅ | Cuallee `is_unique` |
| **Validity** | ✅ % no vacíos | ✅ = 1.0 | ✅ 1−nan_rate | ✅ = 1.0 | PySpark / `isnan` |
| **Timeliness** | — | — | — | ✅ `TIMEDELTA` horas | Cuallee `is_fresh` (no persistentes) |
| **Reasonability** | — | ✅ Tukey IQR | ✅ Tukey IQR | ✅ Tukey epoch | PySpark Pasada 6 (persistentes) |
| **Consistency** | configurable | configurable | configurable | configurable | SodaCore YAML |
| **Integrity** | configurable | configurable | configurable | configurable | SodaCore YAML |
| **Accuracy** | — | — | — | — | requiere fuente externa |

> `NULL` en una dimensión DAMA significa que la métrica **no aplica** a ese tipo de columna, no que haya un problema.

---

## Tablas de resultados

El DDL completo con comentarios está en [`db/schema.sql`](db/schema.sql). Las tablas deben crearse manualmente con un usuario administrador antes de correr el job.

**JOIN:** `profiling_results.run_id = p_control.run_id`

---

### `p_control` — Una fila por ejecución

Registro de control y trazabilidad. Permite saber cuándo se perfiló cada tabla, cuánto tardó y cuántas reglas SodaCore aprobaron.

| Columna | Tipo | Descripción | Cómo leerla |
|---|---|---|---|
| `run_id` | VARCHAR PK | UUID único generado al inicio del run | Llave de join con `profiling_results` |
| `profiling_date` | TIMESTAMPTZ | Timestamp UTC del run | Permite tracking histórico y comparar runs en el tiempo |
| `table_name` | VARCHAR | Tabla fuente evaluada (`schema.tabla`) | Identifica qué tabla se perfiló |
| `profiling_time` | DOUBLE | Duración total en segundos | Si crece mucho entre runs → la tabla creció o hay degradación |
| `spark_app_id` | VARCHAR | Application ID de Spark | Para correlacionar con logs del cluster y Spark UI |
| `column_count` | INTEGER | Columnas evaluadas | Si cambia vs. run anterior → se añadieron/eliminaron columnas |
| `row_count` | BIGINT | Registros evaluados (o tamaño de muestra) | Si se usó `--sample_fraction 0.1`, es el 10% del total |
| `data_count` | BIGINT | Celdas totales = `row_count × column_count` | Métrica de volumen de evaluación |
| `soda_checks_passed` | INTEGER | Checks SodaCore que aprobaron | Si < `soda_checks_total` → hay reglas de negocio violadas |
| `soda_checks_total` | INTEGER | Total de checks SodaCore ejecutados | `0` si no existe YAML para esa tabla (usó fallback) |

**Ejemplo de consulta:**

```sql
-- Historial de runs de una tabla
SELECT run_id, profiling_date, row_count, profiling_time,
       soda_checks_passed::text || '/' || soda_checks_total::text AS soda_ratio
FROM bq_results.p_control
WHERE table_name = 'public.orders'
ORDER BY profiling_date DESC;
```

---

### `profiling_results` — Una fila por columna por ejecución

Contiene dos bloques de información para cada columna evaluada:

1. **Estadísticos descriptivos** — métricas brutas de distribución
2. **Dimensiones DAMA** — ratios 0.0–1.0 de calidad

#### Estadísticos descriptivos

| Columna | Aplica a | Descripción | Cómo leerla |
|---|---|---|---|
| `column_name` | todas | Nombre de la columna | — |
| `data_type` | todas | Tipo Spark: `string`, `int`, `bigint`, `double`, `float`, `timestamp`, `date` | — |
| `null_count` | todas | Valores `NULL` absolutos | `null_count / row_count` = tasa de nulos. Alto → problema de completeness |
| `distinct_count` | todas | Valores únicos (sin contar NULLs) | Si `distinct_count = 1` → columna constante. Si `= row_count` → columna candidata a llave |
| `min_value` | numérico, fecha | Valor mínimo como texto | Para fechas: ISO 8601. Para floats: valor real |
| `max_value` | numérico, fecha | Valor máximo como texto | Comparar con `min_value` para entender el rango |
| `mean` | numérico | Media aritmética de no-nulos | Comparar con `median`: si difieren mucho → distribución sesgada |
| `std_deviation` | numérico | Desviación estándar poblacional | Alto en relación a `mean` → alta dispersión |
| `sum` | numérico | Suma de todos los no-nulos | Útil para columnas de montos/cantidades |
| `q1` | numérico | Percentil 25 (P25) | El 25% de los datos están por debajo de este valor |
| `median` | numérico | Mediana (P50) | Valor central. Más robusto que `mean` ante outliers |
| `q3` | numérico | Percentil 75 (P75) | El 75% de los datos están por debajo de este valor |
| `iqr` | numérico | Rango intercuartil = Q3 − Q1 | Dispersión del 50% central. `IQR ≈ 0` → baja variabilidad |
| `nan_count` | float, double | Conteo de `NaN` (Not a Number) | `NaN` ≠ `NULL`. Si > 0 → hay cálculos inválidos en origen |
| `min_length` | string | Longitud mínima en caracteres | Si `= 0` → hay strings vacíos `""` |
| `max_length` | string | Longitud máxima en caracteres | Si muy alto → posibles datos mal concatenados |
| `outlier_count` | numérico | Valores fuera de `[Q1−1.5×IQR, Q3+1.5×IQR]` | Si alto → distribución anómala o datos corruptos |

#### Dimensiones DAMA (ratio 0.0–1.0)

Todos los valores van de `0.0` (peor) a `1.0` (perfecto). `NULL` indica que la dimensión no aplica al tipo de esa columna.

| Columna | Fórmula | Interpreta un valor bajo como... |
|---|---|---|
| `dama_completeness` | `(row_count - null_count) / row_count` | Hay muchos `NULL`. La columna no está siendo poblada correctamente |
| `dama_uniqueness` | `distinct_count / row_count` | Hay valores duplicados. Evaluar si es intencional (ej: FK) o un defecto |
| `dama_validity` | String: `1 - empty_rate`. Float: `1 - nan_rate`. Int/Date: siempre `1.0` | Para strings: hay campos vacíos `""`. Para floats: hay `NaN` = cálculos inválidos |
| `dama_timeliness` | `% de valores con antigüedad < 48h` | Los datos están desactualizados. Revisar el pipeline de ingesta |
| `dama_reasonability` | `1 - (outlier_count / non_null_count)` | Hay muchos valores atípicos. Revisar distribución con `q1`, `q3`, `iqr` |
| `dama_consistency` | `NULL` por defecto | Requiere configurar reglas en `checks/{schema}_{tabla}.yml` |

**Ejemplo de consulta — columnas con problemas de calidad:**

```sql
SELECT r.column_name, r.data_type,
       r.null_count,
       ROUND(r.dama_completeness::numeric, 3)  AS completeness,
       ROUND(r.dama_uniqueness::numeric, 3)    AS uniqueness,
       ROUND(r.dama_validity::numeric, 3)      AS validity,
       ROUND(r.dama_reasonability::numeric, 3) AS reasonability
FROM bq_results.profiling_results r
JOIN bq_results.p_control c ON r.run_id = c.run_id
WHERE c.table_name = 'public.orders'
  AND c.profiling_date = (SELECT MAX(profiling_date) FROM bq_results.p_control WHERE table_name = 'public.orders')
  AND (
    r.dama_completeness  < 0.95 OR
    r.dama_validity      < 0.99 OR
    r.dama_reasonability < 0.90
  )
ORDER BY r.dama_completeness ASC;
```

---

## Ejecución

### Requisitos

| Requisito | Versión | Verificar |
|---|---|---|
| Python | 3.11.x | `python --version` |
| Java (JDK) | 17 | `java -version` |
| etcd | 3.x | `etcd --version` |
| PostgreSQL | 13+ | base de datos accesible |

### 1. Instalar dependencias

```bash
uv sync
```

### 2. Levantar etcd (local)

```bash
docker run -d --name etcd-local -p 2379:2379 \
  quay.io/coreos/etcd:v3.5.0 \
  etcd --listen-client-urls http://0.0.0.0:2379 \
       --advertise-client-urls http://localhost:2379
```

### 3. Cargar credenciales de BD en etcd

```bash
docker exec etcd-local etcdctl put /blooquality/config_db/local \
  '{"host":"localhost","port":5432,"name":"mi_db","user":"mi_usuario","pass":"mi_password"}'
```

> Si la BD usa Cloud SQL IAM, omite `user` y `pass`. La app detecta el modo IAM automáticamente.

### 4. Crear tablas de destino (una sola vez, como admin)

```bash
psql -U admin -d mi_db -c "CREATE SCHEMA IF NOT EXISTS bq_results;"
# Reemplaza {schema} por bq_results en db/schema.sql y ejecuta:
psql -U admin -d mi_db -f db/schema.sql
```

> Las tablas deben ser creadas por un usuario administrador. El usuario de la aplicación (`bloospark`) solo debe tener permisos `SELECT` e `INSERT`.

```sql
GRANT SELECT, INSERT ON bq_results.p_control         TO "bloospark@bloodev-proci.iam";
GRANT SELECT, INSERT ON bq_results.profiling_results TO "bloospark@bloodev-proci.iam";
```

### 5. Configurar `.env`

```env
ETCD_HOST=localhost
ETCD_PORT=2379
TIMEDELTA=48    # horas para is_fresh (Timeliness en datos no persistentes). Default: 48
```

### 6. Ejecutar el perfilado

```bash
uv run python main.py \
  --source_table public.mi_tabla \
  --tenant local \
  --sample_fraction 1.0
```

| Argumento | Obligatorio | Default | Descripción |
|---|---|---|---|
| `--source_table` | sí | — | Tabla fuente en formato `schema.tabla` |
| `--tenant` | sí | — | Nombre del tenant para leer config desde etcd |
| `--sample_fraction` | no | `1.0` | Fracción de datos: `0.1` = 10% via `TABLESAMPLE BERNOULLI` |

---

## Estructura del proyecto

```
blooquality-profiling/
├── app/
│   ├── config/
│   │   ├── database_config.py   # Modelo de credenciales BD
│   │   └── settings.py          # Settings (etcd_host, etcd_port)
│   ├── di/
│   │   └── container.py         # Inyección de dependencias + CLI args
│   ├── interfaces/
│   │   └── database_config_provider.py
│   ├── service/
│   │   └── etcd_service.py      # Cliente etcd
│   ├── utils/
│   │   └── logger.py
│   └── profiling.py             # Motor de perfilado (3 capas DAMA)
├── checks/
│   ├── _template.yml            # Template SodaCL con todas las opciones
│   └── {schema}_{tabla}.yml     # Reglas de negocio por tabla (añadir aquí)
├── db/
│   └── schema.sql               # DDL con CREATE TABLE y COMMENT ON COLUMN
├── deps/
│   ├── build.gradle.kts         # Descarga JARs (postgres + Cloud SQL IAM)
│   └── jars/                    # JARs compilados
├── main.py                      # Punto de entrada
├── pyproject.toml
└── .env                         # ETCD_HOST, ETCD_PORT
```
