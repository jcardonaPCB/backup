package com.procibernetica.blooquality.dto.request.internal.parameterization;

import jakarta.validation.constraints.NotEmpty;

public class FieldTypeRequest {
    @NotEmpty
    public String name;

    public Long subsidiaryId;
}
