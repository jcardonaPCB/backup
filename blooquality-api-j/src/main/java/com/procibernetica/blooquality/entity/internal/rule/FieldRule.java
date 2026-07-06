package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

import java.util.Set;

/**
 * Generic field rule for blooquality pyspark operations
 * @apiNote A Generic rule, ia an expression that contains a column called '_FIELD_' that is replaced by spark
 * when evaluating it, so in the expression _FIELD_ < 5 if the column/field is called age, the result SQL expression
 * is "age < 5"
 * @implSpec The API doesn't enforce the expression, the front checks it but at business level is not checked right now,
 * the api doesn't care about logic correctness, this is that a rule destined for integers is possible to apply logic for
 * texts
 */
@Entity
@Table(schema = "bq_internal")
@SuperBuilder(toBuilder = true)
@AllArgsConstructor
@NoArgsConstructor
public class FieldRule extends Rule {
    @ManyToMany()
    @JoinTable(
            schema = "bq_internal"
    )
    public Set<SourceField> sourceFields;

    @Override
    public RuleApplicationType getApplicationType() {
        return RuleApplicationType.FIELD;
    }
}
