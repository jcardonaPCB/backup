package com.procibernetica.blooquality.dto.request.internal.rules;

import java.util.List;

public class AIEnrichRuleRequest extends RuleRequest {
    public List<Long> sourceFieldIds;
    public String model;
    public String targetColumn;
}
