package com.procibernetica.blooquality.service.internal.diagnosis;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.internal.diagnosis.FindingRequest;
import com.procibernetica.blooquality.dto.request.queryparams.diagnosis.FindingParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.diagnosis.FindingResponse;
import com.procibernetica.blooquality.entity.internal.diagnosis.Finding;
import com.procibernetica.blooquality.mapper.DiagnosisMapper;
import com.procibernetica.blooquality.repository.internal.diagnosis.FindingRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.internal.parameterization.InformationAssetService;
import com.procibernetica.blooquality.service.internal.parameterization.SourceFieldService;
import com.procibernetica.blooquality.service.internal.rules.RuleService;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;

import java.util.Optional;

@ApplicationScoped
public class FindingService {
    @Inject
    FindingRepository findingRepository;
    @Inject
    QueryMaker queryMaker;
    @Inject
    DiagnosisMapper diagnosisMapper;

    @Inject
    RuleService ruleService;

    @Inject
    InformationAssetService informationAssetService;

    @Inject
    SourceFieldService sourceFieldService;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<FindingResponse> getFindings(FindingParams params){
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.findingRepository.find(query, Sort.by("updatedAt").descending(),queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<FindingResponse>builder().data(entities.list().stream()
                .map(this.diagnosisMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FindingResponse createFinding(FindingRequest request){
        var entity = this.diagnosisMapper.fromRequestToEntity(request);
        entity.rule = ruleService.getRule(request.ruleId);
        entity.informationAsset = informationAssetService.getInformationAsset(request.informationAssetId);
        entity.sourceField = sourceFieldService.getSourceField(request.sourceFieldId);
        this.findingRepository.persist(entity);
        return this.diagnosisMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FindingResponse updateFinding(FindingRequest request, Long id){
        var entity = this.getFinding(id);
        this.diagnosisMapper.updateEntityFromRequest(request, entity);
        //TODO optimize this with checks
        entity.rule = ruleService.getRule(request.ruleId);
        entity.informationAsset = informationAssetService.getInformationAsset(request.informationAssetId);
        entity.sourceField = sourceFieldService.getSourceField(request.sourceFieldId);
        return this.diagnosisMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteFinding (Long id){
        this.findingRepository.deleteById(id);
    }

    @ApplySessionFilter(name = "subsidiary")
    public Finding getFinding(Long id){
        return Optional.ofNullable(
                this.findingRepository.findById(id)
        ).orElseThrow(() -> new NotFoundException("Finding not found"));
    }
}
