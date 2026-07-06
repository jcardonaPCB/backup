package com.procibernetica.blooquality.service.internal.catalog;

import com.procibernetica.blooquality.dto.catalog.ConnectRequest;
import com.procibernetica.blooquality.dto.catalog.ImportRequest;
import com.procibernetica.blooquality.dto.catalog.PreviewRequest;
import com.procibernetica.blooquality.dto.catalog.UpdateStatusRequest;
import com.procibernetica.blooquality.restclient.CatalogResource;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.WebApplicationException;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.rest.client.inject.RestClient;

import java.util.HashMap;
import java.util.Map;

@ApplicationScoped
@JBossLog
public class CatalogService {

    @Inject
    @RestClient
    CatalogResource catalogResource;

    @Inject
    SecurityIdentity identity;

    // -------------------------------------------------------------------------
    // Connection layer
    // -------------------------------------------------------------------------

    public Map<String, Object> connect(ConnectRequest req) {
        Map<String, Object> source = new HashMap<>();
        source.put("engine_type", req.source().engineType());
        source.put("host", req.source().host());
        source.put("database", req.source().database());
        source.put("username", req.source().username());
        source.put("password", req.source().password());
        if (req.source().port() != null) source.put("port", req.source().port());
        if (req.source().schemaName() != null) source.put("schema_name", req.source().schemaName());
        if (req.source().serviceName() != null) source.put("service_name", req.source().serviceName());

        Map<String, Object> payload = new HashMap<>();
        payload.put("operation_type", "connect");
        payload.put("source", source);
        return dispatch(payload);
    }

    public Map<String, Object> disconnect(String connectionId) {
        return dispatch(Map.of("operation_type", "disconnect", "connection_id", connectionId));
    }

    // -------------------------------------------------------------------------
    // Exploration layer
    // -------------------------------------------------------------------------

    public Map<String, Object> listSchemas(String connectionId) {
        return dispatch(Map.of("operation_type", "list_schemas", "connection_id", connectionId));
    }

    public Map<String, Object> listTables(String connectionId, String schema) {
        return dispatch(Map.of("operation_type", "list_tables", "connection_id", connectionId, "schema_name", schema));
    }

    public Map<String, Object> preview(String connectionId, String schema, String table, PreviewRequest req) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("operation_type", "preview");
        payload.put("connection_id", connectionId);
        payload.put("schema_name", schema);
        payload.put("table_name", table);
        payload.put("limit", req.limit());
        return dispatch(payload);
    }

    public Map<String, Object> fullScan(String connectionId, String schema, String table) {
        return dispatch(Map.of(
                "operation_type", "full_scan",
                "connection_id", connectionId,
                "schema_name", schema,
                "table_name", table
        ));
    }

    // -------------------------------------------------------------------------
    // Metadata layer
    // -------------------------------------------------------------------------

    public Map<String, Object> snapshot(String connectionId, String schema) {
        return dispatch(Map.of("operation_type", "snapshot", "connection_id", connectionId, "schema_name", schema));
    }

    public Map<String, Object> fieldTracking(String connectionId, String schema, String table) {
        return dispatch(Map.of(
                "operation_type", "field_tracking",
                "connection_id", connectionId,
                "schema_name", schema,
                "table_name", table
        ));
    }

    public Map<String, Object> blooAudit(String connectionId, String schema) {
        return dispatch(Map.of("operation_type", "bloo_audit", "connection_id", connectionId, "schema_name", schema));
    }

    // -------------------------------------------------------------------------
    // Ingestion layer
    // -------------------------------------------------------------------------

    public Map<String, Object> importTable(ImportRequest req) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("operation_type", "import");
        payload.put("connection_id", req.connectionId());
        payload.put("schema_name", req.schemaName());
        payload.put("source_table", req.sourceTable());
        payload.put("if_exists", req.ifExists() != null ? req.ifExists() : "skip");
        if (req.targetTable() != null && !req.targetTable().isBlank()) {
            payload.put("target_table", req.targetTable());
        }
        return dispatch(payload);
    }

    public Map<String, Object> jobStatus(String jobId) {
        return dispatch(Map.of("operation_type", "job_status", "job_id", jobId));
    }

    public Map<String, Object> getRegistry() {
        return dispatch(Map.of("operation_type", "get_registry"));
    }

    public Map<String, Object> updateStatus(String table, UpdateStatusRequest req) {
        return dispatch(Map.of("operation_type", "update_status", "target_table", table, "status", req.status()));
    }

    // -------------------------------------------------------------------------

    private Map<String, Object> dispatch(Map<String, Object> payload) {
        Map<String, Object> enriched = new HashMap<>(payload);
        String org = identity.getAttribute("org");
        enriched.put("tenant_id", org != null ? org : "default");
        try {
            return catalogResource.call(enriched);
        } catch (WebApplicationException e) {
            log.warnf("Catalog returned %d for operation %s", e.getResponse().getStatus(), enriched.get("operation_type"));
            throw e;
        } catch (Exception e) {
            log.errorf(e, "Unexpected error calling catalog operation %s", enriched.get("operation_type"));
            throw new WebApplicationException("Catalog service unavailable", Response.Status.BAD_GATEWAY);
        }
    }
}
