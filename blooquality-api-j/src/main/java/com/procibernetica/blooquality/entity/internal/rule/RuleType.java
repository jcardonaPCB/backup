package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.BaseChildEntityOptional;
import jakarta.persistence.*;

@Entity
@Table(schema = "bq_internal")
public class RuleType extends BaseChildEntityOptional {
    @Column(unique = true)
    public String name;
}
