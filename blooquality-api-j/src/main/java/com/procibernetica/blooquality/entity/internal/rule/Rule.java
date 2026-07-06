package com.procibernetica.blooquality.entity.internal.rule;

import com.procibernetica.blooquality.entity.internal.BaseChildEntityOptional;
import jakarta.persistence.*;
import java.util.List;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;
import org.hibernate.annotations.JdbcType;
import org.hibernate.dialect.type.PostgreSQLEnumJdbcType;

/**
 * Until now only one rule type was implemented by blooquality, this changed with the addition of a new type,
 * these are the base metadata fields, in reality the only useful ones here are the name, the type, the status
 * and obviously the expression that dictates all
 */
@Entity
@Table(schema = "bq_internal")
@Inheritance(strategy = InheritanceType.JOINED) // The app needs to query by all RuleTypes so this is the best option
@DiscriminatorColumn(name = "application_type") // This is to differentiate the rule type or application type, this is, if the rule applies to field, sources, multisource (NOT IMPLEMENTED), etc
@SuperBuilder(toBuilder = true)
@NoArgsConstructor
@AllArgsConstructor
public abstract class Rule extends BaseChildEntityOptional {
    @Column(nullable = false, unique = true)
    public String name;
    public String description;
    @Column(nullable = false, unique = true)
    public String expression;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public RuleDimension dimension;
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Column(nullable = false)
    public RuleTypeEnum type;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Builder.Default
    public RuleStatus status = RuleStatus.ACTIVE;

    @ManyToOne
    public RuleType ruleType;

    @Column(nullable = true)
    public String model; // AI model name, e.g. gemini-2.0-flash. Only used for AIFunRule.

    @Column(nullable = true)
    public String targetColumn; // Target column for enrichment output. Only used for AIEnrichRule.

    @Column(nullable = true)
    public List<String> contextColumns; // AI contextColumns, only used for AIFunRule

    @Column(nullable = true)
    public Long diagnosisRuleId;


    public abstract RuleApplicationType getApplicationType();
}
