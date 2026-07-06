package com.procibernetica.blooquality.controller.internal.diagnosis;

import com.procibernetica.blooquality.dto.request.internal.diagnosis.FindingRequest;
import com.procibernetica.blooquality.dto.request.queryparams.diagnosis.FindingParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.diagnosis.FindingResponse;
import com.procibernetica.blooquality.service.internal.diagnosis.FindingService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/findings")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class FindingController {
    @Inject
    FindingService findingService;

    @GET
    public PagedResponse<FindingResponse> getFindings(@BeanParam FindingParams params){
        return this.findingService.getFindings(params);
    }

    @POST
    public FindingResponse createFinding(@Valid  FindingRequest request){
        return this.findingService.createFinding(request);
    }

    @PUT
    @Path("/{f_id}")
    public FindingResponse updateFinding(@Valid FindingRequest request, @PathParam("f_id") Long id){
        return this.findingService.updateFinding(request, id);
    }

    @DELETE
    @Path("/{f_id}")
    public RestResponse<Void> deleteFinding(@PathParam("f_id") Long id){
        this.findingService.deleteFinding(id);
        return RestResponse.noContent();
    }

}
