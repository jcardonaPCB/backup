package com.procibernetica.blooquality.restclient;

import com.procibernetica.blooquality.restclient.filter.CatalogClientFilter;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;
import org.eclipse.microprofile.rest.client.annotation.RegisterProvider;
import org.eclipse.microprofile.rest.client.inject.RegisterRestClient;

import java.util.Map;

@RegisterRestClient(configKey = "blooquality-catalog")
@RegisterProvider(CatalogClientFilter.class)
@Path("/")
public interface CatalogResource {

    @POST
    @Consumes(MediaType.APPLICATION_JSON)
    @Produces(MediaType.APPLICATION_JSON)
    Map<String, Object> call(Map<String, Object> payload);
}
