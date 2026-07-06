package com.procibernetica.blooquality.dto.request.data;

import jakarta.validation.constraints.NotEmpty;

import java.util.List;

public class GlossaryRequest {
    @NotEmpty
    public String name;
    @NotEmpty
    public String description;

    public List<Long> sourceFieldIds;
}
