package com.procibernetica.blooquality.dto.catalog;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record UpdateStatusRequest(
        @NotBlank String table,
        @NotBlank @Pattern(regexp = "IMPORTED|VIEWED") String status
) {}
