package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

import java.util.Set;

/**
 * Per jcardona@procibernetica.com request, this rule just holds a call to an already implemented
 * python function, predefined and controlled to avoid RCE
 * Right now the DRY principle is not accomplished because this is the same as FieldRule
 * but the inheritance strategy is for painless update on the future if necessary
 */
@Entity
@Table(schema = "bq_internal")
@SuperBuilder(toBuilder = true)
@AllArgsConstructor
@NoArgsConstructor
public class PythonFunRule extends Rule{
    @ManyToMany()
    @JoinTable(
            schema = "bq_internal"
    )
    public Set<SourceField> sourceFields;


    @Override
    public RuleApplicationType getApplicationType() {
        return RuleApplicationType.PYTHON_FUN;
    }
}
