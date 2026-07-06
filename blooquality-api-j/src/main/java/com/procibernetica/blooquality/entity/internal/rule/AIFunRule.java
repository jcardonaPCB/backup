package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

import java.util.Set;

@Entity
@Table(name = "ai_fun_rule", schema = "bq_internal")
@SuperBuilder(toBuilder = true)
@AllArgsConstructor
@NoArgsConstructor
public class AIFunRule extends Rule {
    @ManyToMany()
    @JoinTable(
            name = "ai_fun_rule_source_field",
            schema = "bq_internal",
            joinColumns = @JoinColumn(name = "ai_fun_rule_id"),
            inverseJoinColumns = @JoinColumn(name = "source_fields_id")
    )
    public Set<SourceField> sourceFields;

    @Override
    public RuleApplicationType getApplicationType() {
        return RuleApplicationType.AI_FUN;
    }
}
