package com.procibernetica.blooquality.entity.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.BaseChildEntityOptional;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

@Entity
@Table(schema = "bq_internal")
@SuperBuilder(toBuilder = true)
@NoArgsConstructor
@AllArgsConstructor
public class FieldType extends BaseChildEntityOptional {
    @Column(nullable = false)
    public String name;
}
