package com.procibernetica.blooquality.service.internal.remediation;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.internal.remediation.FixPlanRequest;
import com.procibernetica.blooquality.dto.request.queryparams.remediation.FixPlanParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.remediation.FixPlanResponse;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlan;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlanStatus;
import com.procibernetica.blooquality.mapper.RemediationMapper;
import com.procibernetica.blooquality.repository.internal.remediation.FixPlanRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.internal.diagnosis.FindingService;
import com.procibernetica.blooquality.service.internal.rules.RuleService;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.NotFoundException;

@ApplicationScoped
public class FixPlanService {

    @Inject
    QueryMaker queryMaker;

    @Inject
    FindingService findingService;

    @Inject
    FixPlanRepository fixPlanRepository;

    @Inject
    RemediationMapper remediationMapper;

    @Inject
    RuleService ruleService;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<FixPlanResponse> getFixPlans(FixPlanParams params){
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.fixPlanRepository.find(query, Sort.by("updatedAt").descending(),queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<FixPlanResponse>builder().data(entities.list().stream()
                .map(this.remediationMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FixPlanResponse createFixPlan(FixPlanRequest request){
        var entity = this.remediationMapper.fromRequestToEntity(request);
        entity.fixRule = this.ruleService.getRule(request.fixRuleId);
        entity.finding = this.findingService.getFinding(request.findingId);
        this.fixPlanRepository.persist(entity);
        return this.remediationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FixPlanResponse updateFixPlan(FixPlanRequest request, Long id){
        var entity = this.getFixPlan(id);
        this.remediationMapper.updateEntityFromRequest(request, entity);
        entity.fixRule = this.ruleService.getRule(request.fixRuleId);
        entity.finding = this.findingService.getFinding(request.findingId);
        return this.remediationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteFixPlan(Long id){
        this.fixPlanRepository.deleteById(id);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FixPlanResponse advancePlan(Long id){
        var plan = this.getFixPlan(id);
        plan.status = switch (plan.status){
            case ANALYSIS -> FixPlanStatus.DEVELOPMENT;
            case DEVELOPMENT -> FixPlanStatus.TESTING;
            case TESTING -> FixPlanStatus.DEPLOYMENT;
            case DEPLOYMENT -> FixPlanStatus.CLOSING;
            case CLOSING -> throw new BadRequestException("Fix plan is already completed");
        };
        return this.remediationMapper.fromEntityToResponse(plan);
    }

    @ApplySessionFilter(name = "subsidiary")
    public FixPlan getFixPlan(Long id){
        return this.fixPlanRepository.findByIdOptional(id).orElseThrow(() -> new NotFoundException("FixPlan not found"));
    }
}
