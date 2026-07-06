package com.procibernetica.blooquality.service.internal.parameterization;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.dto.request.internal.parameterization.FieldTypeRequest;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.FieldTypeResponse;
import com.procibernetica.blooquality.entity.internal.parameterization.FieldType;
import com.procibernetica.blooquality.mapper.ParameterizationMapper;
import com.procibernetica.blooquality.repository.internal.parameterization.FieldTypeRepository;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;

import java.util.Optional;

@ApplicationScoped
public class FieldTypeService {

    @Inject
    FieldTypeRepository fieldTypeRepository;

    @Inject
    ParameterizationMapper parameterizationMapper;


    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<FieldTypeResponse> getFieldTypes(PaginationParams params){
        var entities = this.fieldTypeRepository.findAll(Sort.by("updatedAt").descending())
                .page(Page.of(params.page, params.size));
        return PagedResponse.<FieldTypeResponse>builder().data(entities.list().stream()
                .map(this.parameterizationMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FieldTypeResponse createFieldType(FieldTypeRequest request){
        var entity = this.parameterizationMapper.fromRequestToEntity(request);
        this.fieldTypeRepository.persist(entity);
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public FieldTypeResponse updateFieldType(FieldTypeRequest request, Long id){
        var entity = this.getFieldType(id);
        this.parameterizationMapper.updateEntityFromRequest(request, entity);
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteFieldType(Long id){
        this.fieldTypeRepository.deleteById(id);
    }

    @ApplySessionFilter(name = "subsidiary")
    protected FieldType getFieldType(Long id){
        return Optional.ofNullable(this.fieldTypeRepository.findById(id)).orElseThrow(() -> new NotFoundException("Field type not found"));
    }
}
