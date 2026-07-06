package com.procibernetica.blooquality.controller.internal.parameterization;

import com.procibernetica.blooquality.dto.request.internal.parameterization.SourceFieldRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.SourceFieldParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;
import com.procibernetica.blooquality.service.internal.parameterization.SourceFieldService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;

@Path("/source-fields")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class SourceFieldController {
    @Inject
    SourceFieldService sourceFieldService;

    @GET
    public PagedResponse<SourceFieldResponse> getSourceFields(@BeanParam SourceFieldParams params){
        return this.sourceFieldService.getSourceFields(params);
    }

    @PUT
    @Path("/{sf_id}")
    public SourceFieldResponse editSourceField(@Valid SourceFieldRequest request, @PathParam("sf_id") Long id){
        return this.sourceFieldService.updateSourceField(request, id);
    }

}
