package com.procibernetica.blooquality.restclient.filter;

import com.procibernetica.blooquality.service.gcp.GcpIdentityTokenService;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.client.ClientRequestContext;
import jakarta.ws.rs.client.ClientRequestFilter;
import org.eclipse.microprofile.config.inject.ConfigProperty;

import java.io.IOException;

@ApplicationScoped
public class CatalogClientFilter implements ClientRequestFilter {

    @Inject
    GcpIdentityTokenService identityTokenService;

    @ConfigProperty(name = "catalog.api-key", defaultValue = "")
    String apiKey;

    @Override
    public void filter(ClientRequestContext ctx) throws IOException {
        if (!apiKey.isBlank()) {
            ctx.getHeaders().putSingle("X-API-Key", apiKey);
        }
        identityTokenService.getToken().ifPresent(token ->
                ctx.getHeaders().putSingle("Authorization", "Bearer " + token));
    }
}
