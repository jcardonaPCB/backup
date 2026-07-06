package com.procibernetica.blooquality.dto.request.internal.rules;

import io.smallrye.common.constraint.NotNull;

public class SourceRuleRequest extends RuleRequest{
    @NotNull
    public Long sourceId;
}
