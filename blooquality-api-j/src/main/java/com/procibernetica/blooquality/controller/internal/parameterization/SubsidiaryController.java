package com.procibernetica.blooquality.controller.internal.parameterization;

import com.procibernetica.blooquality.dto.request.internal.parameterization.SubsidiaryRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.SubsidiaryParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SubsidiaryResponse;
import com.procibernetica.blooquality.service.internal.parameterization.SubsidiaryService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/subsidiary")
@Consumes(value = MediaType.APPLICATION_JSON)
@Produces(value = MediaType.APPLICATION_JSON)
@RolesAllowed("admin")
@RunOnVirtualThread
public class SubsidiaryController {
    @Inject
    SubsidiaryService subsidiaryService;

    @GET
    @RolesAllowed({"admin", "subsidiary_user", "user"}) // To a subsidiary user to be able to see its own subsidiaries
    public PagedResponse<SubsidiaryResponse> getSubsidiaries(@BeanParam @Valid SubsidiaryParams params){
        return this.subsidiaryService.getSubsidiaries(params);
    }

    @POST
    public SubsidiaryResponse createSubsidiary(@Valid SubsidiaryRequest request){
        return this.subsidiaryService.createSubsidiary(request);
    }

    @PUT
    @Path("/{subsidiary_id}")
    public SubsidiaryResponse updateSubsidiary(@Valid SubsidiaryRequest request, @PathParam("subsidiary_id") Long id){
        return this.subsidiaryService.updateSubsidiary(request, id);
    }

    @DELETE
    @Path("/{subsidiary_id}")
    public RestResponse<Void> deleteSubsidiary(@PathParam("subsidiary_id") Long id){
        this.subsidiaryService.deleteSubsidiary(id);
        return RestResponse.noContent();
    }
}
