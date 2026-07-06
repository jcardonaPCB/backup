package com.procibernetica.blooquality.controller.debug;

import com.procibernetica.blooquality.service.gcp.GcpIdentityTokenService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.PermitAll;
import jakarta.inject.Inject;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;

import java.util.Map;

@Path("/debug")
@PermitAll
@RunOnVirtualThread
@Produces(MediaType.APPLICATION_JSON)
public class GcpTokenDebugController {

    @Inject
    GcpIdentityTokenService gcpIdentityTokenService;

    @GET
    @Path("/gcp-token")
    public Response getGcpToken() {
        return gcpIdentityTokenService.getToken()
                .map(token -> Response.ok(Map.of("token", token)).build())
                .orElse(Response.status(Response.Status.SERVICE_UNAVAILABLE)
                        .entity(Map.of("error", "GCP metadata server not reachable (dev mode or outside GCP)"))
                        .build());
    }
}
