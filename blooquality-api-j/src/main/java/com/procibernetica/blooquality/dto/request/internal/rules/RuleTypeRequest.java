package com.procibernetica.blooquality.dto.request.internal.rules;

import jakarta.validation.constraints.NotEmpty;

public class RuleTypeRequest {
    @NotEmpty
    public String name;
}
