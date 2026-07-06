package com.procibernetica.blooquality.service.data;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.data.GlossaryRequest;
import com.procibernetica.blooquality.dto.request.queryparams.data.GlossaryParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.data.GlossaryResponse;
import com.procibernetica.blooquality.entity.data.Glossary;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.mapper.DataMapper;
import com.procibernetica.blooquality.repository.data.GlossaryRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.internal.parameterization.SourceFieldService;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.Response;
import org.hibernate.exception.ConstraintViolationException;

import java.util.HashSet;

@ApplicationScoped
public class GlossaryService{

    @Inject
    GlossaryRepository glossaryRepository;

    @Inject
    DataMapper dataMapper;

    @Inject
    QueryMaker queryMaker;

    @Inject
    SourceFieldService sourceFieldService;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<GlossaryResponse> getGlossary(GlossaryParams params){
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.glossaryRepository.find(query, Sort.by("updatedAt").descending(),queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<GlossaryResponse>builder().data(entities.list().stream()
                .map(this.dataMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    private RuntimeException mapConstraintViolation(ConstraintViolationException e){
        return switch (e.getConstraintName()){
            case "glossary_name_key" -> ApiException.builder().code("GLOSSARY_NAME_EXISTS")
                    .status(Response.Status.CONFLICT)
                    .message("A glossary entry with that name already exists ").build();
            case null, default -> e;
        };
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public GlossaryResponse createGlossary(GlossaryRequest request){
        var entity = this.dataMapper.fromRequestToEntity(request);
        entity.sourceFields = new HashSet<>(this.sourceFieldService.getSourceFields(request.sourceFieldIds));
        try{
            this.glossaryRepository.persistAndFlush(entity);
        }catch (ConstraintViolationException e){
            throw this.mapConstraintViolation(e);
        }
        return this.dataMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public GlossaryResponse updateGlossary(GlossaryRequest request, Long id){
        var entity = this.getGlossary(id);
        this.dataMapper.updateEntityFromRequest(request, entity);
        entity.sourceFields = new HashSet<>(this.sourceFieldService.getSourceFields(request.sourceFieldIds));
        return this.dataMapper.fromEntityToResponse(entity);
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public void deleteGlossary(Long id){
        this.glossaryRepository.deleteById(id);
    }

    @ApplySessionFilter(name = "subsidiary")
    protected Glossary getGlossary(Long id){
        return this.glossaryRepository.findByIdOptional(id).orElseThrow(()-> new NotFoundException("Glossary not found"));
    }


}
