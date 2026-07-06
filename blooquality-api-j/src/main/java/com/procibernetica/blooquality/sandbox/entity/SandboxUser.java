package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Entity representing a sandbox user registered via POST /sandbox/register.
 * Each registration generates a new UUID. The same email can register multiple times.
 */
@Entity
@Table(schema = "bq_internal", name = "sandbox_users")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class SandboxUser {

    @Id
    @Column(name = "user_id", nullable = false, updatable = false)
    public UUID userId;

    @Column(nullable = false)
    public String email;

    @Column(name = "created_at", nullable = false, updatable = false)
    public OffsetDateTime createdAt;

    @PrePersist
    public void prePersist() {
        if (userId == null) {
            userId = UUID.randomUUID();
        }
        if (createdAt == null) {
            createdAt = OffsetDateTime.now();
        }
    }
}

