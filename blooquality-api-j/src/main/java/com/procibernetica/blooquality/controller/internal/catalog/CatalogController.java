package com.procibernetica.blooquality.controller.internal.catalog;

import com.procibernetica.blooquality.dto.catalog.ConnectRequest;
import com.procibernetica.blooquality.dto.catalog.ImportRequest;
import com.procibernetica.blooquality.dto.catalog.PreviewRequest;
import com.procibernetica.blooquality.dto.catalog.UpdateStatusRequest;
import com.procibernetica.blooquality.service.internal.catalog.CatalogService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;

import java.util.Map;

@Path("/catalog")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
@Produces(MediaType.APPLICATION_JSON)
@Consumes(MediaType.APPLICATION_JSON)
public class CatalogController {

    @Inject
    CatalogService catalogService;

    // -------------------------------------------------------------------------
    // Connection layer
    // -------------------------------------------------------------------------

    @POST
    @Path("/connections")
    public Response connect(@Valid ConnectRequest request) {
        Map<String, Object> result = catalogService.connect(request);
        return Response.status(Response.Status.CREATED).entity(result).build();
    }

    @DELETE
    @Path("/connections/{connectionId}")
    public Map<String, Object> disconnect(@PathParam("connectionId") String connectionId) {
        return catalogService.disconnect(connectionId);
    }

    // -------------------------------------------------------------------------
    // Exploration layer
    // -------------------------------------------------------------------------

    @GET
    @Path("/connections/{connectionId}/schemas")
    public Map<String, Object> listSchemas(@PathParam("connectionId") String connectionId) {
        return catalogService.listSchemas(connectionId);
    }

    @GET
    @Path("/connections/{connectionId}/schemas/{schema}/tables")
    public Map<String, Object> listTables(
            @PathParam("connectionId") String connectionId,
            @PathParam("schema") String schema) {
        return catalogService.listTables(connectionId, schema);
    }

    @GET
    @Path("/connections/{connectionId}/schemas/{schema}/tables/{table}/preview")
    public Map<String, Object> preview(
            @PathParam("connectionId") String connectionId,
            @PathParam("schema") String schema,
            @PathParam("table") String table,
            @QueryParam("limit") @DefaultValue("100") int limit) {
        return catalogService.preview(connectionId, schema, table, new PreviewRequest(limit));
    }

    @GET
    @Path("/connections/{connectionId}/schemas/{schema}/tables/{table}/scan")
    public Map<String, Object> fullScan(
            @PathParam("connectionId") String connectionId,
            @PathParam("schema") String schema,
            @PathParam("table") String table) {
        return catalogService.fullScan(connectionId, schema, table);
    }

    // -------------------------------------------------------------------------
    // Metadata layer
    // -------------------------------------------------------------------------

    @POST
    @Path("/connections/{connectionId}/schemas/{schema}/snapshot")
    public Map<String, Object> snapshot(
            @PathParam("connectionId") String connectionId,
            @PathParam("schema") String schema) {
        return catalogService.snapshot(connectionId, schema);
    }

    @POST
    @Path("/connections/{connectionId}/schemas/{schema}/tables/{table}/tracking")
    public Map<String, Object> fieldTracking(
            @PathParam("connectionId") String connectionId,
            @PathParam("schema") String schema,
            @PathParam("table") String table) {
        return catalogService.fieldTracking(connectionId, schema, table);
    }

    @GET
    @Path("/connections/{connectionId}/schemas/{schema}/audit")
    public Map<String, Object> blooAudit(
            @PathParam("connectionId") String connectionId,
            @PathParam("schema") String schema) {
        return catalogService.blooAudit(connectionId, schema);
    }

    // -------------------------------------------------------------------------
    // Ingestion layer
    // -------------------------------------------------------------------------

    @POST
    @Path("/imports")
    public Response importTable(@Valid ImportRequest request) {
        Map<String, Object> result = catalogService.importTable(request);
        return Response.status(Response.Status.ACCEPTED).entity(result).build();
    }

    @GET
    @Path("/imports/jobs/{jobId}")
    public Map<String, Object> jobStatus(@PathParam("jobId") String jobId) {
        return catalogService.jobStatus(jobId);
    }

    // -------------------------------------------------------------------------
    // Registry layer
    // -------------------------------------------------------------------------

    @GET
    @Path("/registry")
    public Map<String, Object> getRegistry() {
        return catalogService.getRegistry();
    }

    @PATCH
    @Path("/registry/{table}")
    public Map<String, Object> updateStatus(
            @PathParam("table") String table,
            @Valid UpdateStatusRequest request) {
        return catalogService.updateStatus(table, request);
    }
}
