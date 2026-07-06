```mermaid
flowchart TD

    %% ================================================================
    %% AUTENTICACION
    %% ================================================================
    START([Cliente]) --> AUTH[POST /\nX-API-Key: token\nContent-Type: application/json]
    AUTH --> AUTH_OK{API Key\nválida?}
    AUTH_OK -- No --> ERR_401[401 / 403\nUnauthorized]
    AUTH_OK -- Sí --> DISPATCH[Dispatcher\nlee operation_type]
    DISPATCH --> OP_VALID{operation_type\nexiste?}
    OP_VALID -- No --> ERR_400[400 Bad Request\noperation_type inválido]

    %% ================================================================
    %% CAPA 1 — CONEXION
    %% ================================================================
    OP_VALID -- Sí --> LAYER

    subgraph LAYER ["FLUJO COMPLETO"]
        direction TB

        subgraph CONN ["① CONEXIÓN"]
            direction TB
            C1[operation_type: connect\nsource: engine, host, db, user, pass]
            C1 --> C2{Ping a la\nfuente externa}
            C2 -- Falla --> C_ERR[500 — No se pudo\nconectar a la fuente]
            C2 -- OK --> C3[Guardar credenciales en\nGCP Secret Manager\ncatalog-conn-uuid]
            C3 --> C4[Registrar metadatos en\nbq_catalog.connections\nsin credenciales\nTTL 4 horas]
            C4 --> C5[201 Created\nconnection_id + expires_at]
        end

        subgraph EXPLORE ["② EXPLORACIÓN  connection_id requerido"]
            direction TB
            E1[operation_type: list_schemas\nconnection_id]
            E1 --> E1R[200\nschemas: lista de schemas]

            E2[operation_type: list_tables\nconnection_id + schema_name]
            E2 --> E2R[200\ntables: lista de tablas]

            E3[operation_type: preview\nconnection_id + schema_name\ntable_name + limit=100]
            E3 --> E3R[200\ncolumns + rows N filas\nrow_count]

            E4[operation_type: full_scan\nconnection_id + schema_name\ntable_name\nSIN LIMIT — explícito]
            E4 --> E4R[200\ncolumns + rows TODAS\nrow_count]
        end

        subgraph META ["③ METADATA  connection_id requerido"]
            direction TB
            M1[operation_type: snapshot\nconnection_id + schema_name]
            M1 --> M1A[Leer information_schema\nde fuente externa]
            M1A --> M1B[Guardar en\nbq_catalog.field_snapshots\ncon snapshot_version N+1]
            M1B --> M1R[200\nsnapshot_version + tables_processed\ntotal_fields_saved]

            M2[operation_type: field_tracking\nconnection_id + schema_name\ntable_name]
            M2 --> M2A[Leer campos actuales\nde fuente externa]
            M2A --> M2B[Comparar con último\nsnapshot en field_snapshots]
            M2B --> M2C[Guardar cambios en\nbq_catalog.catalog_changes\ncon tracking_run_id]
            M2C --> M2D[Guardar nuevo snapshot\nversión N+1]
            M2D --> M2R[200\ntracking_run_id\nchanges_detected + changes]

            M3[operation_type: bloo_audit\nconnection_id + schema_name]
            M3 --> M3A[Leer catálogo completo\nde fuente externa\nSolo lectura — sin escritura]
            M3A --> M3R[200\ntables_cataloged\nfields_cataloged]
        end

        subgraph INGEST ["④ INGESTA  connection_id requerido"]
            direction TB

            I1[operation_type: import\nconnection_id + schema_name\nsource_table + target_table\nif_exists: skip o overwrite]
            I1 --> I2[Resolver connection_id\nfetch creds de Secret Manager]
            I2 --> I3{connection_id\nactivo y no expirado?}
            I3 -- No --> I_EXP[410 Gone\nconexión expirada]
            I3 -- Sí --> I4{¿Tabla ya existe\nen table_registry?}

            I4 -- Sí + if_exists=skip --> I_SKIP[409 Conflict\nstatus: skipped\ninfo del registro previo]
            I4 -- No / if_exists=overwrite --> I5[Crear job en\nbq_catalog.import_jobs\nstatus: pending]
            I5 --> I6[202 Accepted\njob_id + status: pending]
            I6 --> I7[[Thread asíncrono]]

            subgraph ASYNC ["Ejecución asíncrona — thread daemon"]
                direction TB
                A1[status → running\nstarted_at = NOW]
                A1 --> A2{engine_type?}
                A2 -- SQL --> A3[build_external_engine\nSELECT * FROM tabla\nchunks de 500 filas\nto_sql → tenant_data]
                A2 -- MongoDB --> A4[build_mongodb_client\ncursor.find skip/limit\nDataFrame → to_sql]
                A3 --> A5{Éxito?}
                A4 --> A5
                A5 -- Sí --> A6[status → done\nrow_count + finished_at\nUPSERT table_registry]
                A5 -- No --> A7[status → failed\nerror_msg + finished_at]
            end

            I7 --> A1

            I8[operation_type: job_status\njob_id]
            I8 --> I8A{job_id\nexiste?}
            I8A -- No --> I8_ERR[404 Not Found]
            I8A -- Sí --> I8B[200\njob: status + row_count\nstarted_at + finished_at]
            I8B --> POLL{status?}
            POLL -- pending / running --> I8
            POLL -- done --> DONE([Fin — Importacion exitosa])
            POLL -- failed --> FAIL([Fin — Importacion fallida\nerror_msg disponible])

            I9[operation_type: get_registry]
            I9 --> I9R[200\nregistro completo de\ntablas importadas]

            I10[operation_type: update_status\ntarget_table + status]
            I10 --> I10A{tabla en\nregistry?}
            I10A -- No --> I10_ERR[404 Not Found]
            I10A -- Sí --> I10R[200\nIMPORTED o VIEWED]
        end

        subgraph DISC ["⑤ DESCONEXIÓN"]
            direction TB
            D1[operation_type: disconnect\nconnection_id]
            D1 --> D2[Eliminar secret de\nGCP Secret Manager]
            D2 --> D3[Eliminar fila de\nbq_catalog.connections]
            D3 --> D4[200 OK\nConexión eliminada]
        end
    end

    %% ================================================================
    %% RESOLUCIÓN DE connection_id (compartida por ②③④)
    %% ================================================================
    DISPATCH -- list_schemas\nlist_tables\npreview\nfull_scan --> EXPLORE
    DISPATCH -- snapshot\nfield_tracking\nbloo_audit --> META
    DISPATCH -- import\njob_status\nget_registry\nupdate_status --> INGEST
    DISPATCH -- connect --> CONN
    DISPATCH -- disconnect --> DISC

    %% ================================================================
    %% VALIDACION COMUN connection_id
    %% ================================================================
    EXPLORE --> CID_CHECK{connection_id\nactivo?}
    META --> CID_CHECK
    CID_CHECK -- No --> ERR_410[410 Gone\nconexión expirada o no encontrada]
    CID_CHECK -- Sí --> RESOLVE[Fetch creds desde\nGCP Secret Manager\nReconstruir ConnectionConfig]

    %% ================================================================
    %% TABLAS INTERNAS
    %% ================================================================
    subgraph DB ["bq_catalog — tablas internas"]
        direction LR
        T1[(connections\nmetadatos TTL\nsin creds)]
        T2[(field_snapshots\nversión por schema/tabla)]
        T3[(catalog_changes\ntracking_run_id)]
        T4[(import_jobs\nstatus del job)]
        T5[(table_registry\nIMPORTED / VIEWED)]
        T6[(tenant_data.*\ntablas importadas)]
    end
```
