package com.procibernetica.blooquality.service.config;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.config.CronJobRequest;
import com.procibernetica.blooquality.dto.request.queryparams.config.CronJobParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.config.CronJobResponse;
import com.procibernetica.blooquality.entity.config.CronJobStatus;
import com.procibernetica.blooquality.mapper.ConfigMapper;
import com.procibernetica.blooquality.repository.config.CronJobRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.internal.parameterization.InformationAssetService;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;

import java.util.Objects;

@ApplicationScoped
public class CronJobService {

    @Inject
    CronJobRepository cronJobRepository;

    @Inject
    QueryMaker queryMaker;

    @Inject
    ConfigMapper configMapper;

    @Inject
    InformationAssetService informationAssetService;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<CronJobResponse> getCronJobs(CronJobParams params){
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.cronJobRepository.find(query, Sort.by("updatedAt").descending(),queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<CronJobResponse>builder().data(entities.list().stream()
                .map(this.configMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public CronJobResponse createCronJob(CronJobRequest request){
        var entity = this.configMapper.fromRequestToEntity(request);
        entity.status = CronJobStatus.ACTIVE; // hardcoded, front doesnt even know about it
        entity.informationAsset = this.informationAssetService.getInformationAsset(request.informationAssetId);
        this.cronJobRepository.persist(entity);
        return this.configMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public CronJobResponse updateCronJob(CronJobRequest request, Long id){
        var entity = this.cronJobRepository.findByIdOptional(id).orElseThrow(() -> new NotFoundException("CronJob not found"));
        this.configMapper.updateEntityFromRequest(request, entity);
        if(!Objects.equals(entity.informationAsset.id, request.informationAssetId)){
            entity.informationAsset = this.informationAssetService.getInformationAsset(request.informationAssetId);
        }
        return this.configMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteCronJob(Long id){
        this.cronJobRepository.deleteById(id);
    }
}
