package com.procibernetica.blooquality.dto.request.internal.extra;

import jakarta.validation.constraints.NotEmpty;
import lombok.Builder;
import org.hibernate.validator.constraints.UUID;

@Builder
public class BlooUserRequest {
    @NotEmpty
    public String username;
    @UUID
    public java.util.UUID id;
}
