package com.procibernetica.blooquality.dto.response.internal.rules;

import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;

import java.util.Set;
import java.util.List;

public class AIFunRuleResponse extends RuleResponse {
    public Set<SourceFieldResponse> sourceFields;
    public String model;
    public List<String> contextColumns;
    public Long diagnosisRuleId;
}
