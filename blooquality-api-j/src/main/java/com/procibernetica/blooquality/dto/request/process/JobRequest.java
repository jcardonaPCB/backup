package com.procibernetica.blooquality.dto.request.process;

import jakarta.validation.constraints.NotNull;

public class JobRequest{
    @NotNull
    public Long sourceId;
}
