package com.procibernetica.blooquality.service.internal.rules;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.dto.request.internal.rules.RuleTypeRequest;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.RuleTypeResponse;
import com.procibernetica.blooquality.entity.internal.rule.RuleType;
import com.procibernetica.blooquality.mapper.RuleMapper;
import com.procibernetica.blooquality.repository.internal.rules.RuleTypeRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Parameters;
import io.quarkus.panache.common.Sort;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;

import java.util.Optional;

@ApplicationScoped
public class RuleTypeService {

    @Inject
    SecurityIdentity identity;

    @Inject
    RuleTypeRepository repository;

    @Inject
    RuleMapper ruleMapper;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<RuleTypeResponse> getRuleTypes(PaginationParams params){
        var entities = this.repository.findAll(Sort.by("updatedAt").descending())
                .page(Page.of(params.page, params.size));
        return PagedResponse.<RuleTypeResponse>builder().data(entities.list().stream()
                .map(this.ruleMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public RuleTypeResponse createRuleType(RuleTypeRequest request){
        var entity = this.ruleMapper.fromRequestToEntity(request);
        this.repository.persist(entity);
        return this.ruleMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public RuleTypeResponse updateRuleType(RuleTypeRequest request, Long id){
        var entity = this.getRuleType(id);
        this.ruleMapper.updateEntityFromRequest(request, entity);
        return this.ruleMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteRuleType(Long id){
        this.repository.deleteById(id);
    }

    @ApplySessionFilter(name = "subsidiary")
    protected RuleType getRuleType(Long id){
        return Optional.ofNullable(this.repository.findById(id)).orElseThrow(() -> new NotFoundException("RUleType not found"));
    }
}
