package com.procibernetica.blooquality.controller.internal.remediation;

import com.procibernetica.blooquality.dto.request.internal.remediation.FixPlanRequest;
import com.procibernetica.blooquality.dto.request.queryparams.remediation.FixPlanParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.remediation.FixPlanResponse;
import com.procibernetica.blooquality.service.internal.remediation.FixPlanService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/plan")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class FixPlanController {
    @Inject
    FixPlanService fixPlanService;

    @GET
    public PagedResponse<FixPlanResponse> getFixPlans(@BeanParam FixPlanParams params){
        return this.fixPlanService.getFixPlans(params);
    }

    @POST
    public FixPlanResponse createFixPlan(@Valid FixPlanRequest request){
        return this.fixPlanService.createFixPlan(request);
    }

    @PUT
    @Path("/{p_id}")
    public FixPlanResponse updateFixPlan(@Valid FixPlanRequest request, @PathParam("p_id") Long id){
        return this.fixPlanService.updateFixPlan(request, id);
    }

    @PATCH
    @Path("/{p_id}")
    public FixPlanResponse advanceFixPlan(@PathParam("p_id") Long id){
        return this.fixPlanService.advancePlan(id);
    }

    @DELETE
    @Path("/{p_id}")
    public RestResponse<Void> deleteFixPlan(@PathParam("p_id") Long id){
        this.fixPlanService.deleteFixPlan(id);
        return RestResponse.noContent();
    }
}
