package com.procibernetica.blooquality.entity.internal;

import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.listener.SubsidiaryAdder;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;
import org.hibernate.annotations.*;

/**
 * This abstract class is just to share a common filter keeping things DRY as possible
 */
@MappedSuperclass
@FilterDef(
        name = "subsidiary",
        parameters = @ParamDef(name = "subsidiaries", type = Long.class),
        applyToLoadByKey = true
)
@Filter(
        name = "subsidiary",
        condition = "( subsidiary_id IN (:subsidiaries) )"
)
@SuperBuilder(toBuilder = true)
@AllArgsConstructor
@NoArgsConstructor
@EntityListeners(SubsidiaryAdder.class)
public abstract class BaseChildEntity extends BaseEntity{

    @ManyToOne(optional = false)
    @JoinColumn(nullable = false)
    public Subsidiary subsidiary;
}
