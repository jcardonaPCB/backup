package com.procibernetica.blooquality.controller.internal.rules;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.dto.request.internal.rules.RuleTypeRequest;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.RuleTypeResponse;
import com.procibernetica.blooquality.service.internal.rules.RuleTypeService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/rule-type")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class RuleTypeController {
    @Inject
    RuleTypeService ruleTypeService;

    @GET
    public PagedResponse<RuleTypeResponse> getRuleTypes(@BeanParam PaginationParams params){
        return this.ruleTypeService.getRuleTypes(params);
    }

    @POST
    public RuleTypeResponse createRule(@Valid RuleTypeRequest request){
        return this.ruleTypeService.createRuleType(request);
    }

    @Path("/{r_id}")
    @PUT
    public RuleTypeResponse updateRule(@Valid RuleTypeRequest request, @PathParam("r_id") Long id){
        return this.ruleTypeService.updateRuleType(request, id);
    }

    @Path("/{r_id}")
    @DELETE
    public RestResponse<Void> deleteRule(@PathParam("r_id") Long id){
        this.ruleTypeService.deleteRuleType(id);
        return RestResponse.noContent();
    }
}
