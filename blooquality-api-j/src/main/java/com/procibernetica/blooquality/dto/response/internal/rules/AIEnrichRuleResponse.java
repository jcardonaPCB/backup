package com.procibernetica.blooquality.dto.response.internal.rules;

import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;

import java.util.Set;

public class AIEnrichRuleResponse extends RuleResponse {
    public Set<SourceFieldResponse> sourceFields;
    public String targetColumn;
}
