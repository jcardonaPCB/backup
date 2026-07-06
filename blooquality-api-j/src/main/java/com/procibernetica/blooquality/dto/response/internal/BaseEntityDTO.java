package com.procibernetica.blooquality.dto.response.internal;

import java.time.Instant;

public abstract class BaseEntityDTO {
    public Long id;
    public Instant createdAt;
    public Instant updatedAt;
}
