package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;


/**
 * A rule that is applied directly to a source
 * @implSpec The API doesnt enforce logic correctness, this is, the expression can be anything, the front checks this logic
 * with the columns but the API doesnt know about the table schema
 */
@Entity
@Table(schema = "bq_internal")
@SuperBuilder(toBuilder = true)
@AllArgsConstructor
@NoArgsConstructor
public class SourceRule extends Rule {
    @OneToOne
    @JoinColumn(nullable = false)
    public Source source;

    @Override
    public RuleApplicationType getApplicationType() {
        return RuleApplicationType.SOURCE;
    }
}
