package com.procibernetica.blooquality.sandbox.dto.request;

import jakarta.validation.constraints.NotNull;

public class SandboxJobRequest {
    @NotNull
    public Long sourceId;
}
