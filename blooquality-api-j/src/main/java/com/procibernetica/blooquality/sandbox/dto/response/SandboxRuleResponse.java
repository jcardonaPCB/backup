package com.procibernetica.blooquality.sandbox.dto.response;
import com.procibernetica.blooquality.entity.internal.rule.RuleApplicationType;
import com.procibernetica.blooquality.entity.internal.rule.RuleDimension;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
/**
 * Simplified rule response for sandbox users (they only see predefined rules to pick from)
 */
@Builder
@AllArgsConstructor
@NoArgsConstructor
public class SandboxRuleResponse {
    public Long id;
    public String name;
    public String description;
    public String expression;
    public RuleDimension dimension;
    public RuleTypeEnum type;
    public RuleApplicationType applicationType;
}
