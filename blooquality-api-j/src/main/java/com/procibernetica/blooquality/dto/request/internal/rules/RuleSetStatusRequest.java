package com.procibernetica.blooquality.dto.request.internal.rules;

import com.procibernetica.blooquality.entity.internal.rule.RuleStatus;
import jakarta.validation.constraints.Size;

import java.util.List;

public class RuleSetStatusRequest {
    @Size(min = 1)
    public List<Long> ruleIds;
    public RuleStatus status;
}
