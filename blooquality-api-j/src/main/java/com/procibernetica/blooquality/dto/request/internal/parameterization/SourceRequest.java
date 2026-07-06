package com.procibernetica.blooquality.dto.request.internal.parameterization;

import jakarta.validation.constraints.*;

import java.util.List;

public class SourceRequest {
    @NotEmpty
    public String name;
    @NotEmpty
    public String sourceTable;
    @NotNull
    public Long subsidiaryId;
}
