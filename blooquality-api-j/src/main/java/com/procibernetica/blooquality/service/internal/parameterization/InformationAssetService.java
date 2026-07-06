package com.procibernetica.blooquality.service.internal.parameterization;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.internal.parameterization.InformationAssetRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.InformationAssetParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.InformationAssetResponse;
import com.procibernetica.blooquality.entity.internal.parameterization.InformationAsset;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.mapper.ParameterizationMapper;
import com.procibernetica.blooquality.repository.internal.parameterization.InformationAssetRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.Response;
import org.hibernate.exception.ConstraintViolationException;

import java.util.HashSet;
import java.util.Objects;
import java.util.Optional;

@ApplicationScoped
public class InformationAssetService {
    @Inject
    ParameterizationMapper parameterizationMapper;

    @Inject
    InformationAssetRepository informationAssetRepository;

    @Inject
    QueryMaker queryMaker;

    @Inject
    SourceService sourceService;

    @Inject
    SubsidiaryService subsidiaryService;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<InformationAssetResponse> getIAs(InformationAssetParams params){
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.informationAssetRepository.find(query, Sort.by("updatedAt").descending(), queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<InformationAssetResponse>builder().data(entities.list().stream()
                .map(this.parameterizationMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    private RuntimeException mapConstraintViolation(ConstraintViolationException e){
        return switch (e.getConstraintName()){
            case "information_asset_name_key" -> ApiException.builder()
                    .code("INFORMATION_ASSET_NAME_EXISTS")
                    .status(Response.Status.CONFLICT)
                    .message("El nombre de ese activo de información ya existe")
                    .build();
            case null, default -> e;
        };
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public InformationAssetResponse createIA(InformationAssetRequest request){
        var entity = this.parameterizationMapper.fromRequestToEntity(request);
        entity.subsidiary = this.subsidiaryService.getSubsidiary(request.subsidiaryId);
        entity.sources = new HashSet<>(this.sourceService.getSources(request.sourceIds));
        try{
            this.informationAssetRepository.persistAndFlush(entity);
        }catch (ConstraintViolationException e){
            throw this.mapConstraintViolation(e);
        }
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public InformationAssetResponse updateIA(InformationAssetRequest request, Long id){
        var entity = this.getInformationAsset(id);
        this.parameterizationMapper.updateEntityFromRequest(request, entity);

        if(!Objects.equals(entity.subsidiary.id, request.subsidiaryId)){
            entity.subsidiary = this.subsidiaryService.getSubsidiary(request.subsidiaryId);
        }

        var actualSources = entity.sources;
        actualSources.removeIf(e ->
                request.sourceIds.stream().noneMatch(
                        u -> u.equals(e.id)
                )
        );
        var toAdd = request.sourceIds.stream().filter(s -> actualSources.stream().noneMatch(i -> i.id.equals(s))).toList();
        entity.sources.addAll(this.sourceService.getSources(toAdd));
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteIA(Long id){
        if(!this.informationAssetRepository.deleteById(id))
            throw new NotFoundException("Information asset not found");

    }

    @ApplySessionFilter(name = "subsidiary")
    public InformationAsset getInformationAsset(Long id){
        return Optional.ofNullable(this.informationAssetRepository.findById(id)).orElseThrow(() -> new NotFoundException("IA not found"));
    }


}
