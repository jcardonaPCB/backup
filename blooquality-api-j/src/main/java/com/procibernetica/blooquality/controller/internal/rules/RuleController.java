package com.procibernetica.blooquality.controller.internal.rules;

import com.procibernetica.blooquality.dto.request.internal.rules.*;
import com.procibernetica.blooquality.dto.request.queryparams.rules.RuleParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.ExternalRuleResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.RuleResponse;
import com.procibernetica.blooquality.service.internal.rules.RuleService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.validation.Validator;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

import java.util.List;
import java.util.UUID;

@Path("/rules")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class RuleController {

    @Inject
    private RuleService ruleService;

    @Inject
    Validator validator;

    @GET
    public PagedResponse<RuleResponse> getRules(@BeanParam RuleParams params){
        return ruleService.getRules(params);
    }

    @POST
    public RuleResponse createRule(@Valid RuleRequest request){
        return this.ruleService.createRule(request);
    }

    @GET
    @Path("/external/{er_id}")
    public List<ExternalRuleResponse> getERule(@PathParam("er_id")UUID id){
        return this.ruleService.getExternalRule(id);
    }

    @POST
    @Path("/external/{er_id}")
    public List<ExternalRuleResponse> editERule(@PathParam("er_id") UUID id, @Valid ExternalRuleRequest request){
        return this.ruleService.setExternalRuleSf(id,request);
    }

    @PATCH
    public RestResponse<Void> updateRule(@Valid RuleSetStatusRequest request){
        this.ruleService.setBatchStatus(request);
        return RestResponse.noContent();
    }

    @Path("/{r_id}")
    @PUT
    public RuleResponse updateRule(RuleRequest request, @PathParam("r_id") Long id){
        // Manual validation due to the polymorphism
        switch (request.applicationType){
            case SOURCE -> validator.validate((SourceRuleRequest) request);
            case FIELD -> validator.validate((FieldRuleRequest) request);
        }
        return this.ruleService.updateRule(request, id);
    }

    @Path("/{r_id}")
    @DELETE
    public RestResponse<Void> deleteRule(@PathParam("r_id") Long id){
        this.ruleService.deleteRule(id);
        return RestResponse.noContent();
    }
}
