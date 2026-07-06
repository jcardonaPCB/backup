package com.procibernetica.blooquality.dto.response.internal.rules;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.entity.internal.rule.RuleApplicationType;
import com.procibernetica.blooquality.entity.internal.rule.RuleDimension;
import com.procibernetica.blooquality.entity.internal.rule.RuleStatus;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;

public class RuleResponse extends BaseEntityDTO {
    public String name;
    public String description;
    public String expression;
    public RuleDimension dimension;
    public RuleTypeEnum type;
    public RuleStatus status;
    public RuleTypeResponse ruleType;
    public RuleApplicationType applicationType;
}
