package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import jakarta.persistence.*;
import lombok.*;

import java.io.Serializable;
import java.util.UUID;

@Builder
@AllArgsConstructor
@NoArgsConstructor
@Entity
@Table(schema = "bq_internal")
@IdClass(ExternalRule.ExternalRuleId.class)
public class ExternalRule {
    @Id
    @ManyToOne
    public SourceField sf;

    @Id
    public UUID externalRule;


    @Data
    public static class ExternalRuleId implements Serializable{
        public SourceField sf;
        public UUID externalRule;
    }
}
