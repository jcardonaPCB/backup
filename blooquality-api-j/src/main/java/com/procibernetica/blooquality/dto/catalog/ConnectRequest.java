package com.procibernetica.blooquality.dto.catalog;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

public record ConnectRequest(
        @NotNull @Valid ConnectionSourceDTO source
) {}
