package com.procibernetica.blooquality.dto.response.internal.rules;

import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;

import java.util.Set;

public class FieldRuleResponse extends RuleResponse{
    public Set<SourceFieldResponse> sourceFields;
}
