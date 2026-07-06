package com.procibernetica.blooquality.controller.internal.parameterization;

import com.procibernetica.blooquality.dto.request.internal.parameterization.InformationAssetRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.InformationAssetParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.InformationAssetResponse;
import com.procibernetica.blooquality.service.internal.parameterization.InformationAssetService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/information-assets")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class InformationAssetController {
    @Inject
    InformationAssetService informationAssetService;

    @GET
    public PagedResponse<InformationAssetResponse> getIAs(@BeanParam InformationAssetParams params){
        return this.informationAssetService.getIAs(params);
    }

    @POST
    public InformationAssetResponse createIA(@Valid InformationAssetRequest request){
        return this.informationAssetService.createIA(request);
    }

    @PUT
    @Path("/{ia_id}")
    public InformationAssetResponse updateIA(@Valid InformationAssetRequest request, @PathParam("ia_id") Long id){
        return this.informationAssetService.updateIA(request, id);
    }

    @DELETE
    @Path("/{ia_id}")
    public RestResponse<Void> deleteIA(@PathParam("ia_id") Long id){
        this.informationAssetService.deleteIA(id);
        return RestResponse.noContent();
    }

}
