package com.procibernetica.blooquality.controller.internal.parameterization;

import com.procibernetica.blooquality.dto.request.internal.parameterization.SourceRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.SourceParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceResponse;
import com.procibernetica.blooquality.service.internal.parameterization.SourceService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/source")
@Consumes(value = MediaType.APPLICATION_JSON)
@Produces(value = MediaType.APPLICATION_JSON)
@RolesAllowed({"admin"})
@RunOnVirtualThread
public class SourceController {
    @Inject
    SourceService sourceService;


    @GET
    @RolesAllowed({"admin", "subsidiary_user"})
    public PagedResponse<SourceResponse> getSources(@BeanParam @Valid SourceParams params){
        return sourceService.getSources(params);
    }

    @POST
    public SourceResponse createSource(@Valid SourceRequest request){
        return this.sourceService.createSource(request);
    }


    @PUT
    @Path("/{source_id}")
    public SourceResponse updateSource(@Valid SourceRequest request, @PathParam("source_id") Long id){
        return this.sourceService.updateSource(request,id);
    }


    @DELETE
    @Path("/{source_id}")
    public RestResponse<Void> deleteSource(@PathParam("source_id") Long id){
        this.sourceService.deleteSource(id);
        return RestResponse.noContent();
    }

}
