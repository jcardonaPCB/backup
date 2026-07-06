package com.procibernetica.blooquality.restclient;

import com.procibernetica.blooquality.dto.views.ConfigDTO;
import com.procibernetica.blooquality.dto.views.externalrule.GenConfigRequest;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;
import org.eclipse.microprofile.rest.client.inject.RegisterRestClient;

@RegisterRestClient(configKey = "blooquality-rulemaker")
@Path("/api/v1/config")
public interface RuleMakerResource {
    @POST
    @Consumes(MediaType.APPLICATION_JSON)
    @Produces(MediaType.APPLICATION_JSON)
    ConfigDTO getConfigRules(GenConfigRequest request);
}
