package com.procibernetica.blooquality.service.internal.rules;

import com.google.common.collect.Sets;
import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.dto.request.internal.rules.*;
import com.procibernetica.blooquality.dto.request.queryparams.rules.RuleParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.ExternalRuleResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.RuleResponse;
import com.procibernetica.blooquality.entity.internal.rule.*;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.mapper.RuleMapper;
import com.procibernetica.blooquality.repository.internal.rules.ExternalRuleRepository;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.internal.parameterization.SourceFieldService;
import com.procibernetica.blooquality.service.internal.parameterization.SourceService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.panache.common.Page;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.Response;
import org.hibernate.Session;
import org.hibernate.exception.ConstraintViolationException;
import org.hibernate.query.criteria.HibernateCriteriaBuilder;

import java.util.*;
import java.util.stream.Collectors;

@ApplicationScoped
public class RuleService {

    @Inject
    QueryMaker queryMaker;

    @Inject
    RuleRepository ruleRepository;

    @Inject
    RuleMapper ruleMapper;

    @Inject
    RuleTypeService ruleTypeService;

    @Inject
    SourceFieldService sourceFieldService;

    @Inject
    SourceService sourceService;

    @Inject
    ExternalRuleRepository externalRuleRepository;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<RuleResponse> getRules(RuleParams params){
        var maker = this.queryMaker.generateQuery((HibernateCriteriaBuilder) Panache.getEntityManager().getCriteriaBuilder(), params, Rule.class);
        var cq = maker.getItem1();
        var countQuery = maker.getItem2();
        var rule = Panache.getEntityManager().createQuery(cq)
                .setFirstResult(params.page * params.size)
                .setMaxResults(params.size)
                .getResultList();

        long total = Panache.getEntityManager().createQuery(countQuery).getSingleResult();
        return PagedResponse.<RuleResponse>builder().data(rule.stream()
                .map(this.ruleMapper::fromEntityToResponse).toList()).total(total).build();
    }

    private RuntimeException mapRuleConstraint(ConstraintViolationException e){
        return switch (e.getConstraintName()){
            case "uk_rule_name" -> new ApiException("RULE_NAME_EXISTS", "Rule with that name already exists", Response.Status.CONFLICT);
            case null, default -> e;
        };
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public RuleResponse createRule(RuleRequest request){
        try{
            return switch (request.applicationType){
                case FIELD -> {
                    var req = (FieldRuleRequest) request;
                    var entity = (FieldRule) this.ruleMapper.fromRequestToEntity(req);
                    if(request.ruletypeId != null){
                        entity.ruleType = this.ruleTypeService.getRuleType(req.ruletypeId);
                    }
                    entity.sourceFields = new HashSet<>(this.sourceFieldService.getSourceFields(req.sourceFieldIds));
                    this.ruleRepository.persistAndFlush(entity);
                    yield this.ruleMapper.fromEntityToResponse(entity);
                }

                case PYTHON_FUN -> {
                    var req = (PythonFunRuleRequest) request;
                    var entity = (PythonFunRule) this.ruleMapper.fromRequestToEntity(req);
                    if(request.ruletypeId != null){
                        entity.ruleType = this.ruleTypeService.getRuleType(req.ruletypeId);
                    }
                    entity.sourceFields = new HashSet<>(this.sourceFieldService.getSourceFields(req.sourceFieldIds));
                    this.ruleRepository.persistAndFlush(entity);
                    yield this.ruleMapper.fromEntityToResponse(entity);
                }

                case AI_FUN -> {
                    var req = (AIFunRuleRequest) request;
                    var entity = (AIFunRule) this.ruleMapper.fromRequestToEntity(req);
                    if(request.ruletypeId != null){
                        entity.ruleType = this.ruleTypeService.getRuleType(req.ruletypeId);
                    }
                    entity.sourceFields = new HashSet<>(this.sourceFieldService.getSourceFields(req.sourceFieldIds));
                    if (req.contextFieldIds != null && !req.contextFieldIds.isEmpty()) {
                    entity.contextColumns = this.sourceFieldService.getSourceFields(req.contextFieldIds)
                            .stream().map(sf -> sf.name).toList();
                    }
                    if (req.diagnosisRuleId != null) {
                    this.ruleRepository.findByIdOptional(req.diagnosisRuleId)
                            .orElseThrow(() -> new jakarta.ws.rs.NotFoundException("La regla de diagnóstico con ID " + req.diagnosisRuleId + " no existe."));
                    entity.diagnosisRuleId = req.diagnosisRuleId;
                    }
                    this.ruleRepository.persistAndFlush(entity);
                    yield this.ruleMapper.fromEntityToResponse(entity);
                }

                case AI_ENRICHMENT -> {
                    var req = (AIEnrichRuleRequest) request;
                    var entity = (AIEnrichRule) this.ruleMapper.fromRequestToEntity(req);
                    if(request.ruletypeId != null){
                        entity.ruleType = this.ruleTypeService.getRuleType(req.ruletypeId);
                    }
                    entity.sourceFields = new HashSet<>(this.sourceFieldService.getSourceFields(req.sourceFieldIds));
                    this.ruleRepository.persistAndFlush(entity);
                    yield this.ruleMapper.fromEntityToResponse(entity);
                }

                case SOURCE -> {
                    var req = (SourceRuleRequest) request;
                    var entity = (SourceRule) this.ruleMapper.fromRequestToEntity(req);
                    if(request.ruletypeId != null){
                        entity.ruleType = this.ruleTypeService.getRuleType(req.ruletypeId);
                    }
                    entity.source = this.sourceService.getSource(req.sourceId);
                    this.ruleRepository.persistAndFlush(entity);
                    yield this.ruleMapper.fromEntityToResponse(entity);
                }
            };
        }catch (ConstraintViolationException e){
            throw this.mapRuleConstraint(e);
        }
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public RuleResponse updateRule(RuleRequest request, Long id){
        var rule = this.getRule(id);
        if(request.ruletypeId != null){
            rule.ruleType = this.ruleTypeService.getRuleType(request.ruletypeId);
        }
        var toSave = switch (request.applicationType){
            case FIELD -> {
                var entity = (FieldRule) rule;
                var req = (FieldRuleRequest) request;

                var actualSF = entity.sourceFields;
                actualSF.removeIf(
                        e ->
                                req.sourceFieldIds.stream().noneMatch(
                                        u -> u.equals(e.id)
                                )
                );
                var toAdd = req.sourceFieldIds.stream().filter(s -> actualSF.stream().noneMatch(i -> i.id.equals(s))).toList();
                var sf = this.sourceFieldService.getSourceFields(toAdd);
                entity.sourceFields.addAll(sf);
                yield entity;
            }
            case PYTHON_FUN -> {
                var entity = (PythonFunRule) rule;
                var req = (PythonFunRuleRequest) request;

                var actualSF = entity.sourceFields;
                actualSF.removeIf(
                        e ->
                                req.sourceFieldIds.stream().noneMatch(
                                        u -> u.equals(e.id)
                                )
                );
                var toAdd = req.sourceFieldIds.stream().filter(s -> actualSF.stream().noneMatch(i -> i.id.equals(s))).toList();
                var sf = this.sourceFieldService.getSourceFields(toAdd);
                entity.sourceFields.addAll(sf);
                yield entity;
            }
            case AI_FUN -> {
                var entity = (AIFunRule) rule;
                var req = (AIFunRuleRequest) request;

                var actualSF = entity.sourceFields;
                actualSF.removeIf(
                        e ->
                                req.sourceFieldIds.stream().noneMatch(
                                        u -> u.equals(e.id)
                                )
                );
                var toAdd = req.sourceFieldIds.stream().filter(s -> actualSF.stream().noneMatch(i -> i.id.equals(s))).toList();
                var sf = this.sourceFieldService.getSourceFields(toAdd);
                entity.sourceFields.addAll(sf);
                if (req.diagnosisRuleId != null) {
                    this.ruleRepository.findByIdOptional(req.diagnosisRuleId)
                            .orElseThrow(() -> new NotFoundException("La regla de diagnóstico con ID " + req.diagnosisRuleId + " no existe."));
                    entity.diagnosisRuleId = req.diagnosisRuleId;
                } else {
                    entity.diagnosisRuleId = null;
                }
                yield entity;
            }
            case AI_ENRICHMENT -> {
                var entity = (AIEnrichRule) rule;
                var req = (AIEnrichRuleRequest) request;

                var actualSF = entity.sourceFields;
                actualSF.removeIf(e -> req.sourceFieldIds.stream().noneMatch(u -> u.equals(e.id)));
                var toAdd = req.sourceFieldIds.stream().filter(s -> actualSF.stream().noneMatch(i -> i.id.equals(s))).toList();
                entity.sourceFields.addAll(this.sourceFieldService.getSourceFields(toAdd));
                entity.targetColumn = req.targetColumn;
                entity.model = req.model;
                yield entity;
            }
            case SOURCE -> // The source is not modifiable, the expression is just tinkered for its source so modifying it defeat its purpose,
                    rule;
        };
        this.ruleMapper.updateEntityFromRequest(request, toSave);
        try{
            Panache.flush();
        }catch (ConstraintViolationException e){
            throw this.mapRuleConstraint(e);
        }
        return this.ruleMapper.fromEntityToResponse(rule);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteRule(Long id){
        this.ruleRepository.deleteById(id);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void setBatchStatus(RuleSetStatusRequest request){
        this.ruleRepository.update("status = ?1 where id in ?2", request.ruleIds, request.status);
    }

    @ApplySessionFilter(name = "subsidiary")
    public Rule getRule(Long id){
        return Optional.ofNullable(this.ruleRepository.findById(id)).orElseThrow(() -> new NotFoundException("Rule not found"));
    }

    // External rules, same service to keep things simple

    /**
     * Because the rule services owns the rules, this just brings the UUID the front has to then join them,
     * this is just to check the source fields attached to the rules and modify them
     */
    public List<ExternalRuleResponse> getExternalRule(UUID id){
        // TODO should this be paged?
        return this.externalRuleRepository.find("externalRule", id).list()
                .stream().map(this.ruleMapper::fromEntityToResponse).toList();
    }

    /**
     * Sets the external rule sourcefields, this is just for reference for the orchestrator to create the job
     */
    @Transactional
    public List<ExternalRuleResponse> setExternalRuleSf(UUID externalRuleId, ExternalRuleRequest request){
        var actual = this.externalRuleRepository.find("externalRule", externalRuleId).list();
        var currentSF = actual.stream().map(s -> s.sf.id).collect(Collectors.toSet());
        var newAs = new HashSet<>(request.sfIds);
        Sets.difference(newAs, currentSF).forEach(s -> {
            var e  = ExternalRule.builder()
                    .externalRule(externalRuleId)
                    .sf(this.sourceFieldService.getSourceField(s))
                    .build();
            this.externalRuleRepository.persist(e);
        });

        Sets.difference(currentSF, newAs).forEach(s -> this.externalRuleRepository.delete("sf.id = ?1 AND externalRule = ?2", s, externalRuleId));
        return actual.stream().map(this.ruleMapper::fromEntityToResponse).toList();
    }

    public PagedResponse<ExternalRuleResponse> getExternalRules(PaginationParams paginationParams){
        var data = this.externalRuleRepository.findAll().page(Page.of(paginationParams.page, paginationParams.size));
        return PagedResponse.<ExternalRuleResponse>builder()
                .data(data.list().stream().map(this.ruleMapper::fromEntityToResponse).toList())
                .total(data.count())
                .build();
    }

}
