# blooquality-catalog — API Reference

## Base URL

```
POST https://blooquality-catalog-491988234394.us-east1.run.app/
Content-Type: application/json
X-API-Key: <valor-del-secreto>
```

Todos los endpoints usan el mismo método **POST**. La operación se determina por el campo `operation_type` del body.

---

## Autenticación

Todas las peticiones deben incluir el header `X-API-Key` con el valor de la API Key.

**La API Key está almacenada en Google Cloud Secret Manager:**

```
Proyecto : 491988234394
Secreto  : CATALOG-API-KEY
Versión  : latest
```

Para obtener el valor del secreto (requiere permisos `secretmanager.versions.access`):

```bash
gcloud secrets versions access latest \
  --secret="CATALOG-API-KEY" \
  --project="491988234394"
```

> El valor retornado por ese comando es el que se envía en el header, **no** el path del secreto.

**Uso en la petición:**
```
X-API-Key: <valor-retornado-por-gcloud>
```

| Código | Causa                        |
|--------|------------------------------|
| `401`  | Header `X-API-Key` ausente   |
| `403`  | API Key inválida             |

---

## Flujo de uso

La API requiere una **conexión activa** para operar sobre fuentes externas. El flujo típico es:

1. **`connect`** → obtener `connection_id` (válido 4 horas)
2. Ejecutar las operaciones deseadas usando ese `connection_id`
3. **`disconnect`** → limpiar la conexión al terminar

Las operaciones `get_registry` y `update_status` no requieren `connection_id` (operan sobre datos ya importados).

---

## Operaciones disponibles

Todas las peticiones deben incluir `"operation_type"` como campo obligatorio.

| `operation_type` | Capa        | HTTP | Descripción                                         |
|------------------|-------------|------|-----------------------------------------------------|
| `connect`        | Connection  | 201  | Valida conexión y retorna `connection_id` (TTL 4h)  |
| `disconnect`     | Connection  | 200  | Elimina la conexión y sus credenciales              |
| `list_schemas`   | Exploration | 200  | Lista schemas/bases de datos disponibles            |
| `list_tables`    | Exploration | 200  | Lista tablas de un schema                           |
| `preview`        | Exploration | 200  | Primeras N filas de una tabla (default 100)         |
| `full_scan`      | Exploration | 200  | Tabla completa sin límite de filas                  |
| `snapshot`       | Metadata    | 200  | Guarda snapshot versionado de columnas del schema   |
| `field_tracking` | Metadata    | 200  | Detecta cambios vs. snapshot previo                 |
| `bloo_audit`     | Metadata    | 200  | Auditoría read-only del schema                      |
| `import`         | Ingestion   | 202  | Importa tabla a `tenant_data` (asíncrono)           |
| `job_status`     | Ingestion   | 200  | Consulta el estado de un job de importación         |
| `get_registry`   | Ingestion   | 200  | Lista todas las tablas importadas                   |
| `update_status`  | Ingestion   | 200  | Marca tabla como `IMPORTED` o `VIEWED`              |

---

## Connection layer

### 1. connect

Valida la conexión a la fuente externa, almacena las credenciales en Secret Manager y retorna un `connection_id` que se usa en todas las operaciones siguientes. La conexión expira automáticamente a las 4 horas.

**Request**
```json
{
  "operation_type": "connect",
  "source": {
    "engine_type": "postgresql",
    "host": "10.0.0.1",
    "port": 5432,
    "database": "ventas_db",
    "username": "admin",
    "password": "contraseña",
    "schema_name": "public"
  }
}
```

**Campos de `source`**

| Campo          | Tipo    | Requerido               | Descripción                                               |
|----------------|---------|-------------------------|-----------------------------------------------------------|
| `engine_type`  | string  | ✅                      | Motor de la fuente (ver motores soportados abajo)         |
| `host`         | string  | ✅ (excl. sqlite)       | Host o IP del servidor                                    |
| `port`         | integer | ❌                      | Puerto (se usa el default del motor si se omite)          |
| `database`     | string  | ✅                      | Nombre de la base de datos (o ruta al `.db` en SQLite)    |
| `username`     | string  | ✅ (excl. sqlite/mongo) | Usuario                                                   |
| `password`     | string  | ✅ (excl. sqlite/mongo) | Contraseña                                                |
| `schema_name`  | string  | ❌                      | Schema fuente (no aplica en MySQL/MariaDB/MongoDB/SQLite)  |
| `service_name` | string  | ❌                      | Oracle: service name (si se omite usa `database` como SID)|

**Motores soportados (`engine_type`)**

| Valor        | Puerto default | Notas                                    |
|--------------|----------------|------------------------------------------|
| `postgresql` | 5432           |                                          |
| `mysql`      | 3306           |                                          |
| `mariadb`    | 3306           | Compatible con driver MySQL              |
| `mssql`      | 1433           | Requiere ODBC Driver 17 en el servidor   |
| `oracle`     | 1521           | Usar `service_name` para Oracle 12c+     |
| `sqlite`     | —              | Solo requiere `database` con ruta al `.db`|
| `mongodb`    | 27017          | `username` y `password` son opcionales   |

**Respuesta** `201`
```json
{
  "status": "success",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "engine_type": "postgresql",
  "database": "ventas_db",
  "expires_at": "2026-05-13T14:00:00"
}
```

**Respuesta** `500` — fuente inalcanzable
```json
{
  "status": "error",
  "message": "No se pudo conectar a la fuente: ..."
}
```

---

### 2. disconnect

Elimina las credenciales de Secret Manager y el registro de la conexión activa.

**Request**
```json
{
  "operation_type": "disconnect",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

| Campo           | Tipo   | Requerido | Descripción          |
|-----------------|--------|-----------|----------------------|
| `connection_id` | string | ✅        | ID de la conexión    |

**Respuesta** `200`
```json
{
  "status": "success",
  "message": "Conexión eliminada"
}
```

**Respuesta** `410` — conexión no encontrada o expirada
```json
{
  "status": "error",
  "message": "connection_id 'a1b2c3...' no encontrado o expirado (TTL 4h)"
}
```

---

## Exploration layer

> Todas las operaciones de esta capa requieren un `connection_id` activo.

### 3. list_schemas

Lista los schemas (o bases de datos) disponibles en la fuente externa.

**Request**
```json
{
  "operation_type": "list_schemas",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

| Campo           | Tipo   | Requerido | Descripción       |
|-----------------|--------|-----------|-------------------|
| `connection_id` | string | ✅        | ID de la conexión |

**Respuesta** `200`
```json
{
  "status": "success",
  "schemas": ["public", "ventas", "contabilidad"],
  "total": 3
}
```

---

### 4. list_tables

Lista las tablas de un schema específico en la fuente externa.

**Request**
```json
{
  "operation_type": "list_tables",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public"
}
```

| Campo           | Tipo   | Requerido | Descripción                |
|-----------------|--------|-----------|----------------------------|
| `connection_id` | string | ✅        | ID de la conexión          |
| `schema_name`   | string | ✅        | Schema a listar            |

**Respuesta** `200`
```json
{
  "status": "success",
  "schema_name": "public",
  "tables": ["clientes", "ordenes", "productos"],
  "total": 3
}
```

---

### 5. preview

Devuelve las primeras N filas de una tabla (default 100, máximo 10 000).

**Request**
```json
{
  "operation_type": "preview",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public",
  "table_name": "clientes",
  "limit": 10
}
```

| Campo           | Tipo    | Requerido | Descripción                              |
|-----------------|---------|-----------|------------------------------------------|
| `connection_id` | string  | ✅        | ID de la conexión                        |
| `schema_name`   | string  | ✅        | Schema donde está la tabla               |
| `table_name`    | string  | ✅        | Tabla a consultar                        |
| `limit`         | integer | ❌        | Filas a retornar (1–10 000, default 100) |

**Respuesta** `200`
```json
{
  "status": "success",
  "columns": ["id", "nombre", "email"],
  "rows": [
    {"id": 1, "nombre": "Ana García", "email": "ana@ejemplo.com"},
    {"id": 2, "nombre": "Luis Pérez", "email": "luis@ejemplo.com"}
  ],
  "row_count": 2
}
```

---

### 6. full_scan

Retorna la tabla completa sin límite de filas. Usar con precaución en tablas grandes.

**Request**
```json
{
  "operation_type": "full_scan",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public",
  "table_name": "clientes"
}
```

| Campo           | Tipo   | Requerido | Descripción                |
|-----------------|--------|-----------|----------------------------|
| `connection_id` | string | ✅        | ID de la conexión          |
| `schema_name`   | string | ✅        | Schema donde está la tabla |
| `table_name`    | string | ✅        | Tabla a leer               |

**Respuesta** `200`
```json
{
  "status": "success",
  "columns": ["id", "nombre", "email"],
  "rows": [
    {"id": 1, "nombre": "Ana García", "email": "ana@ejemplo.com"}
  ],
  "row_count": 1
}
```

---

## Metadata layer

> Todas las operaciones de esta capa requieren un `connection_id` activo. No soportadas en MongoDB (excepto `bloo_audit`).

### 7. snapshot

Escanea todas las tablas del schema en la fuente externa y guarda un snapshot versionado de sus columnas en `bq_catalog.field_snapshots`. Ejecutar antes de la primera detección de cambios.

**Request**
```json
{
  "operation_type": "snapshot",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public"
}
```

| Campo           | Tipo   | Requerido | Descripción              |
|-----------------|--------|-----------|--------------------------|
| `connection_id` | string | ✅        | ID de la conexión        |
| `schema_name`   | string | ✅        | Schema a escanear        |

**Respuesta** `200`
```json
{
  "status": "success",
  "schema_name": "public",
  "snapshot_version": 3,
  "tables_processed": 12,
  "total_fields_saved": 148
}
```

---

### 8. field_tracking

Compara las columnas actuales de una tabla contra el último snapshot y reporta columnas añadidas, eliminadas o con tipo modificado. Los cambios se persisten en `bq_catalog.catalog_changes`. Guarda automáticamente un nuevo snapshot de la tabla analizada.

**Request**
```json
{
  "operation_type": "field_tracking",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public",
  "table_name": "clientes"
}
```

| Campo           | Tipo   | Requerido | Descripción                |
|-----------------|--------|-----------|----------------------------|
| `connection_id` | string | ✅        | ID de la conexión          |
| `schema_name`   | string | ✅        | Schema donde está la tabla |
| `table_name`    | string | ✅        | Tabla a analizar           |

**Respuesta** `200`
```json
{
  "status": "success",
  "schema_name": "public",
  "table_name": "clientes",
  "tracking_run_id": "f7e6d5c4-b3a2-1098-fedc-ba9876543210",
  "changes_detected": 2,
  "changes": [
    {
      "table_name": "clientes",
      "column_name": "telefono",
      "old_type": null,
      "new_type": "character varying",
      "change_type": "ADDED",
      "detected_at": "2026-05-13T10:00:00",
      "schema_name": "public"
    },
    {
      "table_name": "clientes",
      "column_name": "codigo_postal",
      "old_type": "integer",
      "new_type": "text",
      "change_type": "TYPE_CHANGED",
      "detected_at": "2026-05-13T10:00:00",
      "schema_name": "public"
    }
  ]
}
```

**Tipos de cambio (`change_type`)**

| Valor          | Descripción                    |
|----------------|-------------------------------|
| `ADDED`        | Columna nueva detectada        |
| `REMOVED`      | Columna eliminada              |
| `TYPE_CHANGED` | El tipo de dato cambió         |

---

### 9. bloo_audit

Auditoría read-only del schema: cuenta tablas y campos catalogados sin persistir datos. Soporta MongoDB (retorna conteo de colecciones).

**Request**
```json
{
  "operation_type": "bloo_audit",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public"
}
```

| Campo           | Tipo   | Requerido | Descripción                            |
|-----------------|--------|-----------|----------------------------------------|
| `connection_id` | string | ✅        | ID de la conexión                      |
| `schema_name`   | string | ❌        | Schema a auditar (default: `"public"`) |

**Respuesta** `200`
```json
{
  "status": "success",
  "schema_name": "public",
  "tables_cataloged": 12,
  "fields_cataloged": 148
}
```

---

## Ingestion layer

### 10. import

Importa una tabla desde la fuente externa hacia `tenant_data` en PostgreSQL. La operación es **asíncrona**: retorna `202` con un `job_id` inmediatamente. Usar `job_status` para consultar el resultado.

El nombre de la tabla de destino sigue la convención por defecto:
```
{source_table}_{engine_type}_imported
```

**Request**
```json
{
  "operation_type": "import",
  "connection_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "schema_name": "public",
  "source_table": "clientes",
  "target_table": "clientes_postgresql_imported",
  "if_exists": "skip"
}
```

| Campo           | Tipo   | Requerido | Descripción                                                                              |
|-----------------|--------|-----------|------------------------------------------------------------------------------------------|
| `connection_id` | string | ✅        | ID de la conexión                                                                        |
| `schema_name`   | string | ✅        | Schema fuente donde está la tabla                                                        |
| `source_table`  | string | ✅        | Nombre de la tabla/colección a importar                                                  |
| `target_table`  | string | ❌        | Nombre en destino. Si se omite, se genera como `{source_table}_{engine_type}_imported`   |
| `if_exists`     | string | ❌        | Política si ya fue importada: `"skip"` (default) o `"overwrite"`                        |

**Respuesta** `202` — job creado
```json
{
  "status": "accepted",
  "job_id": "c9d8e7f6-a5b4-3210-9876-543210fedcba",
  "status": "pending"
}
```

**Respuesta** `409` — tabla ya importada y `if_exists: "skip"`
```json
{
  "status": "skipped",
  "message": "'clientes' ya fue importada. Usa if_exists: 'overwrite' para reimportar.",
  "registry": {
    "target_table": "clientes_postgresql_imported",
    "status": "IMPORTED",
    "row_count": 1523,
    "imported_at": "2026-05-13T10:00:00"
  }
}
```

---

### 11. job_status

Consulta el estado de un job de importación asíncrona.

**Request**
```json
{
  "operation_type": "job_status",
  "job_id": "c9d8e7f6-a5b4-3210-9876-543210fedcba"
}
```

| Campo    | Tipo   | Requerido | Descripción         |
|----------|--------|-----------|---------------------|
| `job_id` | string | ✅        | ID del job (UUID)   |

**Respuesta** `200`
```json
{
  "status": "success",
  "job": {
    "job_id": "c9d8e7f6-a5b4-3210-9876-543210fedcba",
    "schema_name": "public",
    "source_table": "clientes",
    "target_table": "clientes_postgresql_imported",
    "if_exists": "skip",
    "status": "done",
    "row_count": 1523,
    "error_msg": null,
    "created_at": "2026-05-13T10:00:00",
    "started_at": "2026-05-13T10:00:01",
    "finished_at": "2026-05-13T10:00:05"
  }
}
```

**Estados del job (`status`)**

| Valor     | Descripción                          |
|-----------|--------------------------------------|
| `pending` | En cola, aún no iniciado             |
| `running` | En ejecución                         |
| `done`    | Completado exitosamente              |
| `failed`  | Falló — ver `error_msg` para detalle |

**Respuesta** `404` — job no encontrado
```json
{
  "status": "error",
  "message": "job_id 'c9d8e7...' no encontrado"
}
```

---

### 12. get_registry

Lista todas las tablas importadas desde fuentes externas con su estado y metadatos de origen.

**Request**
```json
{
  "operation_type": "get_registry"
}
```

**Respuesta** `200`
```json
{
  "status": "success",
  "total": 2,
  "registry": [
    {
      "id": 1,
      "source_engine": "postgresql",
      "source_host": "10.0.0.1",
      "source_database": "ventas_db",
      "source_schema": "public",
      "source_table": "clientes",
      "target_table": "clientes_postgresql_imported",
      "status": "VIEWED",
      "row_count": 1523,
      "imported_at": "2026-05-13T10:00:00",
      "last_viewed_at": "2026-05-13T11:30:00",
      "notes": null
    }
  ]
}
```

---

### 13. update_status

Marca una tabla del registro como `IMPORTED` (re-importada) o `VIEWED` (revisada por un analista).

**Request**
```json
{
  "operation_type": "update_status",
  "target_table": "clientes_postgresql_imported",
  "status": "VIEWED"
}
```

| Campo          | Tipo   | Requerido | Descripción                                 |
|----------------|--------|-----------|---------------------------------------------|
| `target_table` | string | ✅        | Nombre de la tabla en `tenant_data`         |
| `status`       | string | ✅        | `"IMPORTED"` o `"VIEWED"`                  |

**Respuesta** `200`
```json
{
  "status": "success",
  "message": "Estado de 'clientes_postgresql_imported' actualizado a 'VIEWED'"
}
```

**Respuesta** `404` — tabla no encontrada en el registro
```json
{
  "status": "error",
  "message": "Tabla 'clientes_postgresql_imported' no encontrada"
}
```

---

## Errores generales

| Código | Causa                                                      |
|--------|------------------------------------------------------------|
| `400`  | `operation_type` ausente o no válido                       |
| `401`  | Header `X-API-Key` ausente                                 |
| `403`  | API Key inválida                                           |
| `404`  | Recurso no encontrado (ej. job_id, tabla en registro)      |
| `409`  | Tabla ya importada y política `if_exists: "skip"`          |
| `410`  | `connection_id` no encontrado o expirado (TTL 4h)          |
| `422`  | Error de validación en parámetros del request              |
| `500`  | Error interno del servidor                                 |

**Formato de error**
```json
{
  "status": "error",
  "message": "Descripción del error"
}
```

---

## Tablas internas

| Tabla                        | Descripción                                                    |
|------------------------------|----------------------------------------------------------------|
| `bq_catalog.connections`     | Metadatos de conexiones activas (sin credenciales, TTL 4h)     |
| `bq_catalog.field_snapshots` | Snapshots versionados de columnas por tabla/schema             |
| `bq_catalog.catalog_changes` | Historial de cambios detectados por field tracking             |
| `bq_catalog.table_registry`  | Registro de tablas importadas desde fuentes externas           |
| `bq_catalog.import_jobs`     | Jobs de importación asíncrona con su estado y resultado        |
| `tenant_data.*`              | Tablas importadas desde fuentes externas                       |
