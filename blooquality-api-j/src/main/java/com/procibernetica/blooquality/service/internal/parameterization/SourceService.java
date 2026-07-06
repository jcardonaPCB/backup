package com.procibernetica.blooquality.service.internal.parameterization;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.internal.parameterization.SourceRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.SourceParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceResponse;
import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.mapper.ParameterizationMapper;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.TableService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.Response;
import org.hibernate.exception.ConstraintViolationException;
import java.util.List;

@ApplicationScoped
public class SourceService {
    @Inject
    SourceRepository sourceRepository;

    @Inject
    QueryMaker queryMaker;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    @Inject
    ParameterizationMapper parameterizationMapper;

    @Inject
    TableService tableService;

    @Inject
    SourceFieldService sourceFieldService;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<SourceResponse> getSources(SourceParams params){
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.sourceRepository.find(query, Sort.by("updatedAt").descending(),queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<SourceResponse>builder().data(entities.list().stream()
                .map(this.parameterizationMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    private RuntimeException mapConstraintViolation(ConstraintViolationException e){
        return switch (e.getConstraintName()){
            case "source_name_key" -> ApiException.builder()
                    .code("SOURCE_NAME_EXISTS")
                    .message("A source with that name already exists")
                    .status(Response.Status.CONFLICT)
                    .build();
            case null, default -> e;
        };
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public SourceResponse createSource(SourceRequest request) {
        var entity = this.parameterizationMapper.fromRequestToEntity(request);
        if(request.subsidiaryId != null){
            entity.subsidiary = this.subsidiaryRepository.findByIdOptional(request.subsidiaryId).orElseThrow(() -> new NotFoundException("Subsidiary not found by that id"));
        }
        var columns = this.tableService.getTableColumns(request.sourceTable);
        if(columns.isEmpty()){
            throw new BadRequestException("Table '" + request.sourceTable + "' has no columns or doesn't exist in tenant_data schema");
        }
        entity.sourceFields = this.sourceFieldService.createSourceFields(columns, entity);
        try{
            sourceRepository.persistAndFlush(entity);
        }catch (ConstraintViolationException e){
            throw this.mapConstraintViolation(e);
        }
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public SourceResponse updateSource(SourceRequest request, Long id){
        var entity = this.sourceRepository.findById(id);
        if(entity == null){
            throw new NotFoundException("Source not found");
        }
        this.parameterizationMapper.updateEntityFromRequest(request, entity);
        try {
            Panache.flush();
        }catch (ConstraintViolationException e){
            throw this.mapConstraintViolation(e);
        }
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteSource(Long id){
        this.sourceRepository.deleteById(id);
    }

    @ApplySessionFilter(name = "subsidiary")
    public Source getSource(Long id){
        return this.sourceRepository.findByIdOptional(id).orElseThrow(() -> new NotFoundException("Source not found"));
    }

    @ApplySessionFilter(name = "subsidiary")
    protected List<Source> getSources(List<Long> ids){
        return this.sourceRepository.find("id in ?1", ids).list();
    }
}
