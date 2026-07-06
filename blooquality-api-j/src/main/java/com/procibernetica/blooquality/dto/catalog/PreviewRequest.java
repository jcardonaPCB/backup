package com.procibernetica.blooquality.dto.catalog;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

public record PreviewRequest(
        @Min(1) @Max(10000) int limit
) {
    public PreviewRequest() { this(100); }
}
