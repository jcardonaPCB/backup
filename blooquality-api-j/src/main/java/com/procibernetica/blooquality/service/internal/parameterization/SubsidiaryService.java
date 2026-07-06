package com.procibernetica.blooquality.service.internal.parameterization;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import com.procibernetica.blooquality.dto.request.internal.extra.BlooUserRequest;
import com.procibernetica.blooquality.dto.request.internal.parameterization.SubsidiaryRequest;
import com.procibernetica.blooquality.dto.request.queryparams.parameterization.SubsidiaryParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SubsidiaryResponse;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.mapper.ParameterizationMapper;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.repository.util.QueryMaker;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.panache.common.Page;
import io.quarkus.panache.common.Sort;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.enterprise.context.control.ActivateRequestContext;
import jakarta.inject.Inject;
import jakarta.persistence.EntityManagerFactory;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.Response;
import org.hibernate.SessionFactory;
import org.hibernate.exception.ConstraintViolationException;

import java.util.*;

@ApplicationScoped
public class SubsidiaryService {

    @Inject
    SecurityIdentity identity;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    @Inject
    ParameterizationMapper parameterizationMapper;

    @Inject
    QueryMaker queryMaker;

    @ApplySessionFilter(name = "subsidiary")
    public PagedResponse<SubsidiaryResponse> getSubsidiaries(SubsidiaryParams params) {
        var maker = this.queryMaker.generateQuery(params);
        var query = maker.getItem1();
        var queryParams = maker.getItem2();
        var entities = this.subsidiaryRepository.find(query, Sort.by("updatedAt").descending(),queryParams)
                .page(Page.of(params.page, params.size));
        return PagedResponse.<SubsidiaryResponse>builder().data(entities.list().stream().map(this.parameterizationMapper::fromEntityToResponse).toList()).total(entities.count()).build();
    }

    private RuntimeException mapConstraintException(ConstraintViolationException e){
        return switch (e.getConstraintName()){
            case "uk_subsidiary_nit" -> ApiException.builder()
                    .code("SUBSIDIARY_NIT_EXISTS")
                    .message("A subsidiary with that nit already exists")
                    .status(Response.Status.CONFLICT)
                    .build();
            case "uk_subsidiary_name" -> ApiException.builder()
                    .code("SUBSIDIARY_NAME_EXISTS")
                    .message("A subsidiary with that name already exists")
                    .status(Response.Status.CONFLICT)
                    .build();
            case null, default -> e;
        };
    }

    @Transactional
    public SubsidiaryResponse createSubsidiary(SubsidiaryRequest request) {
        // Add the invoker to the request
        var users = new LinkedList<>(request.users);
        users.add(BlooUserRequest.builder().id(UUID.fromString(identity.getPrincipal().getName())).username(identity.getAttribute("org")).build());
        request.users = users;
        var entity = this.parameterizationMapper.fromRequestToEntity(request);
        entity.users.forEach(e -> e.subsidiary = entity);
        try{
            this.subsidiaryRepository.persistAndFlush(entity);
        }catch (ConstraintViolationException e){
            throw this.mapConstraintException(e);
        }
        return this.parameterizationMapper.fromEntityToResponse(entity); // Return the new entity just in case
    }

    @Transactional
    public SubsidiaryResponse updateSubsidiary(SubsidiaryRequest request, Long id) {
        var entity = this.subsidiaryRepository.findById(id);
        if (entity == null) {
            throw new NotFoundException("Subsidiary with id: " + id + " not found");
        }
        var actualUsers = new LinkedList<>(entity.users);
        this.parameterizationMapper.updateEntityFromRequest(request, entity);

        //Remove 'removed' users
        actualUsers.removeIf(e ->
                !e.userId.equals(UUID.fromString(this.identity.getPrincipal().getName())) &&
                        request.users.stream().noneMatch(
                                u -> u.id.equals(e.userId)
                        )
        );
        for(var userReq: request.users){
            var alreadyExists = actualUsers.stream().anyMatch(
                    u -> u.userId.equals(userReq.id)
            );
            if(!alreadyExists){
                var n = this.parameterizationMapper.fromRequestToEntity(userReq);
                n.subsidiary = entity;
                actualUsers.add(n);
            }
        }
        try{
            Panache.flush();
        }catch (ConstraintViolationException e){
            throw this.mapConstraintException(e);
        }
        return this.parameterizationMapper.fromEntityToResponse(entity);
    }


    @Transactional
    public void deleteSubsidiary(Long id) {
        this.subsidiaryRepository.deleteById(id);
    }

    @ApplySessionFilter(name = "subsidiary")
    public Subsidiary getSubsidiary(Long id){
        return Optional.ofNullable(this.subsidiaryRepository.findById(id)).orElseThrow(() -> new NotFoundException("Subsidiary not found"));
    }

    @Inject
    EntityManagerFactory emf;
    /**
     * @implNote Don't use securityIdentity here again because it will call the augmentor again and so on
     * @param userId the user to check on the db
     * @return list of user subsidiary ids
     */
    public List<Long> getUserSubsidiaries(UUID userId, String tenantId){
        try(var session = this.emf.unwrap(SessionFactory.class)
                .withOptions()
                .tenantIdentifier((Object) tenantId)
                .openSession()){

            var subs = session.createQuery("SELECT s.id FROM Subsidiary s JOIN s.users u WHERE u.userId = :id", Long.class)
                    .setParameter("id", userId)
                    .getResultList();
            if (subs.isEmpty()){
                throw ApiException.builder().status(Response.Status.BAD_REQUEST)
                        .code("USER_WITHOUT_SUBSIDIARY").message("User is not an Admin and doesnt belong to a subsidiary")
                        .build();
            }
            return subs;
        }

    }

}