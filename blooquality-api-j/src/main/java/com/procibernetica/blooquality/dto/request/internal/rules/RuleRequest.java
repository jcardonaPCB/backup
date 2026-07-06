package com.procibernetica.blooquality.dto.request.internal.rules;

import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.procibernetica.blooquality.entity.internal.rule.RuleApplicationType;
import com.procibernetica.blooquality.entity.internal.rule.RuleDimension;
import com.procibernetica.blooquality.entity.internal.rule.RuleStatus;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

/**
 * Because a base abstract class cannot be instantiated, jackson fails on a base deserialization
 * 2 solutions for this, or manually parse the incoming body, or let jackson handle it with this metadata
 * I picked the metadata one for being easier, unless the rule types grow to a point where this becomes messy
 * is a good and simple solution
 */
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXISTING_PROPERTY,
        property = "applicationType",
        visible = true
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = FieldRuleRequest.class, name = "FIELD"),
        @JsonSubTypes.Type(value = SourceRuleRequest.class, name = "SOURCE"),
        @JsonSubTypes.Type(value = PythonFunRuleRequest.class, name = "PYTHON_FUN"),
        @JsonSubTypes.Type(value = AIFunRuleRequest.class, name = "AI_FUN"),
        @JsonSubTypes.Type(value = AIEnrichRuleRequest.class, name = "AI_ENRICHMENT")
})
public abstract class RuleRequest {
    @NotEmpty
    public String name;
    public String description;
    @NotEmpty
    public String expression;
    @NotNull
    public RuleDimension dimension;

    public Long ruletypeId;
    @NotNull
    public RuleTypeEnum type;
    @NotNull
    public RuleStatus status;

    @NotNull
    public RuleApplicationType applicationType;
}
