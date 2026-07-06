package com.procibernetica.blooquality.entity.data;

import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import jakarta.persistence.*;

import java.util.Set;

@Entity
@Table(schema = "bq_internal")
public class Glossary extends BaseChildEntity {
    @Column(nullable = false, unique = true)
    public String name;
    @Column(nullable = false)
    public String description;

    @ManyToMany
    @JoinTable(
            schema = "bq_internal"
    )
    public Set<SourceField> sourceFields;
}
