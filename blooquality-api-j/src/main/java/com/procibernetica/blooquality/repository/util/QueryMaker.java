package com.procibernetica.blooquality.repository.util;

import com.procibernetica.blooquality.annotations.QueryMakerRelation;
import com.procibernetica.blooquality.entity.internal.BaseEntity;
import io.smallrye.mutiny.tuples.Tuple2;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import org.hibernate.query.criteria.HibernateCriteriaBuilder;
import org.hibernate.query.criteria.JpaCriteriaQuery;

import java.lang.reflect.Field;
import java.util.*;

@ApplicationScoped
public class QueryMaker {

    /**
     * Simple Query builder for panache given some entity params
     * @param params BeanParam with the fieldNames equal to the Entity fields
     * @apiNote This is intended to be invoked when the params are simple; this is, follow the rule that all match their counterparts on the entity side and
     * contains no relations (not supported), if this is not met, a Hibernate Semantic error surely will be thrown
     * @return Tuple2 containing the 1. Query, 2. A map with the params to pass to panache
     */
    public Tuple2<String, Map<String, Object>> generateQuery(Object params){
        Map<String, Object> queryParams = new HashMap<>();
        var query = new ArrayList<String>();
        for (Field field : params.getClass().getDeclaredFields()) {
            //Quarkus seems to add some fields for the reflection annotation so ignore it
            if(field.getName().startsWith("__quarkus")){
                continue;
            }
            field.setAccessible(true);
            try {
                Object value = field.get(params);
                if(value == null)
                    continue;
                if (field.getType().equals(String.class)) {
                    query.add(field.getName() + " ilike :" + field.getName());
                    queryParams.put(field.getName(), value+"%");
                }else{
                    query.add(field.getName() + " = :" + field.getName());
                    queryParams.put(field.getName(), value);
                }
            } catch (IllegalAccessException e) {
                throw new RuntimeException("Error accessing field: " + field.getName(), e);
            }
        }
        return Tuple2.of(String.join(" and ", query), queryParams);
    }

    /**
     * This is an impl using Hibernate criteria query, the other one is an easier impl aimed for simple queries using panache
     * @param cb Hibernate criteria builder from panache
     * @param params BeanParam containing the params
     * @param entityClass the hibernate entity class
     * @return A tuple 2: 1. The JpaCriteria to get the entities, 2. a JpaCriteria for counting aimed for pagination
     * @param <T> an hibernate class, this is designed for internal entities so T needs to extend the BaseEntity class, for correctness, functionality wise it doesn't matter
     */
    public <T extends BaseEntity> Tuple2<JpaCriteriaQuery<T>, JpaCriteriaQuery<Long>> generateQuery(HibernateCriteriaBuilder cb, Object params, Class<T> entityClass){
        var cq = cb.createQuery(entityClass);
        var root = cq.from(entityClass);
        var predicates = new ArrayList<Predicate>();

        for (Field field : params.getClass().getDeclaredFields()) {
            if (field.getName().startsWith("__quarkus")) continue;
            field.setAccessible(true);

            try {
                Object value = field.get(params);
                if (value == null) continue;

                var rel = field.getAnnotation(QueryMakerRelation.class);
                if (rel != null) {
                    if(rel.needsJoin()){
                        var join = root.join(rel.baseEntity(), JoinType.INNER);
                        predicates.add(cb.equal(join.get(rel.fieldName()), value));
                    }else{
                        predicates.add(cb.equal(root.get(rel.baseEntity()).get(rel.fieldName()), value));
                    }
                    continue;
                }

                // Normal field
                if (field.getType().equals(String.class)) {
                    predicates.add(cb.like(cb.lower(root.get(field.getName())), value.toString().toLowerCase() + "%"));
                } else {
                    predicates.add(cb.equal(root.get(field.getName()), value));
                }

            } catch (IllegalAccessException e) {
                throw new RuntimeException("Error accessing field: " + field.getName(), e);
            }
        }

        cq.where(predicates.toArray(new Predicate[0]));
        var countQuery = cb.createQuery(Long.class);
        var countRoot = countQuery.from(entityClass);
        countQuery.select(cb.count(countRoot));
        countQuery.where(predicates.toArray(new Predicate[0]));
        return Tuple2.of(cq, countQuery);

    }
}
