package com.procibernetica.blooquality.dto.request.internal.rules;

import java.util.List;

public class AIFunRuleRequest extends RuleRequest {
    public List<Long> sourceFieldIds;
    public String model;
    public List<Long> contextFieldIds;
    public Long diagnosisRuleId;
}
