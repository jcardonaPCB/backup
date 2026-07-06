package com.procibernetica.blooquality.controller.data;

import com.procibernetica.blooquality.dto.request.data.GlossaryRequest;
import com.procibernetica.blooquality.dto.request.queryparams.data.GlossaryParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.data.GlossaryResponse;
import com.procibernetica.blooquality.service.data.GlossaryService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/glossary")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class GlossaryController {

    @Inject
    GlossaryService glossaryService;

    @GET
    public PagedResponse<GlossaryResponse> getGlossary(@BeanParam GlossaryParams params) {
        return this.glossaryService.getGlossary(params);
    }

    @POST
    public GlossaryResponse createGlossary(@Valid GlossaryRequest request){
        return this.glossaryService.createGlossary(request);
    }

    @PUT
    @Path("/{g_id}")
    public GlossaryResponse updateGlossary(@Valid GlossaryRequest request, @PathParam("g_id") Long id){
        return this.glossaryService.updateGlossary(request, id);
    }

    @DELETE
    @Path("/{g_id}")
    public RestResponse<Void> deleteGlossary(@PathParam("g_id") Long id){
        this.glossaryService.deleteGlossary(id);
        return RestResponse.noContent();
    }
}
