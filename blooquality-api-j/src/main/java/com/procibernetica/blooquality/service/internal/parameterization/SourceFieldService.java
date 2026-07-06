package com.procibernetica.blooquality.service.internal.parameterization;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.internal.parameterization.SourceFieldRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.SourceFieldParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;
import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import com.procibernetica.blooquality.mapper.ParameterizationMapper;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceFieldRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import com.procibernetica.blooquality.service.TableService;
import io.smallrye.mutiny.tuples.Tuple2;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import org.hibernate.query.criteria.HibernateCriteriaBuilder;

import java.util.List;
import java.util.Objects;
import java.util.Optional;

@ApplicationScoped
public class SourceFieldService {

    @Inject
    SourceFieldRepository sourceFieldRepository;

    @Inject
    QueryMaker queryMaker;

    @Inject
    ParameterizationMapper parameterizationMapper;

    @Inject
    FieldTypeService fieldTypeService;

    @Inject
    SourceFieldService self;

    @ApplySessionFilter(name = "subsidiaryChain")
    public PagedResponse<SourceFieldResponse> getSourceFields(SourceFieldParams params){
        var em  = this.sourceFieldRepository.getEntityManager();
        var maker = this.queryMaker.generateQuery((HibernateCriteriaBuilder) em.getCriteriaBuilder(),params, SourceField.class);
        var cq = maker.getItem1();
        var countQuery = maker.getItem2();
        var fields = em.createQuery(cq)
                .setFirstResult(params.page * params.size)
                .setMaxResults(params.size)
                .getResultList();

        long total = em.createQuery(countQuery).getSingleResult();
        return PagedResponse.<SourceFieldResponse>builder().data(fields.stream()
                .map(this.parameterizationMapper::fromEntityToResponse).toList()).total(total).build();
    }

    @Transactional
    @ApplySessionFilter(name = "subsidiary")
    public SourceFieldResponse updateSourceField(SourceFieldRequest request, Long id){
        var entity = self.getSourceField(id);
        if(request.typeId != null){
            if(entity.type == null || !Objects.equals(entity.type.id, request.typeId)){
                entity.type = this.fieldTypeService.getFieldType(request.typeId);
            }
        }
        this.parameterizationMapper.updateEntityFromRequest(request, entity);
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }

    @ApplySessionFilter(name = "subsidiaryChain")
    public List<SourceField> getSourceFields(List<Long> ids){
        return this.sourceFieldRepository.find("id in ?1", ids).list();
    }

    @ApplySessionFilter(name = "subsidiaryChain")
    public SourceField getSourceField(Long id){
        return Optional.ofNullable(this.sourceFieldRepository.findById(id)).orElseThrow(()
                -> new NotFoundException("SourceField not found"));
    }

    /**
     * Based on the {@link TableService#getTableColumns(String)}
     * creates the initial source fields, sourcefields are not created manually, is the result of the creation of a
     * source thus the 'protected'
     * @return list of the created source fields attached to source
     */
    protected List<SourceField> createSourceFields(List<Tuple2<String,String>> data, Source source){
        return data.stream().map(s -> SourceField.builder()
                .name(s.getItem1())
                .internalType(s.getItem2())
                .source(source)
                .build()
        ).toList();
    }
}
