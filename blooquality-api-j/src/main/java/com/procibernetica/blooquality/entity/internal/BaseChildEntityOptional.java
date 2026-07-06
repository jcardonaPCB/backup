package com.procibernetica.blooquality.entity.internal;

import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.listener.SubsidiaryAdder;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MappedSuperclass;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

/**
 * This is the same as the other base entity with the removed constraint that the subsidiary needs to be tied,
 * this is for shared entities that makes sense (eg rules, field, types, labels, etc) but not for things like sources,
 * fix plans, ias etc
 */
@MappedSuperclass
@FilterDef(
        name = "subsidiary",
        parameters = @ParamDef(name = "subsidiaries", type = Long.class),
        applyToLoadByKey = true
)
@Filter(
        name = "subsidiary",
        condition = "( subsidiary_id IN (:subsidiaries) OR subsidiary_id IS NULL)"
)
@SuperBuilder(toBuilder = true)
@AllArgsConstructor
@NoArgsConstructor
@EntityListeners(SubsidiaryAdder.class)
public abstract class BaseChildEntityOptional extends BaseEntity{
    @ManyToOne
    public Subsidiary subsidiary;
}
