package com.procibernetica.blooquality.entity.tokens;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Holds the current token balance for the tenant that owns this database.
 * Since each tenant has its own isolated PostgreSQL database (resolved via etcd +
 * {@code InternalTenantResolver}), there is no {@code tenant_id} column —
 * the DB connection itself is the isolation boundary.
 *
 * <p>Uses {@code @Version} optimistic locking to prevent concurrent over-draws.
 */
@Entity
@Table(schema = "bq_internal", name = "spark_tokens")
@AllArgsConstructor
@NoArgsConstructor
@Builder(toBuilder = true)
@Getter
@Setter
public class TokenBalance {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long id;

    @Column(nullable = false, precision = 18, scale = 4)
    public BigDecimal balance;

    @Column(nullable = false)
    public boolean balanceWarning = false;

    @Version
    @Column(nullable = false)
    public long version;

    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    public Instant createdAt;

    @UpdateTimestamp
    @Column(nullable = false)
    public Instant updatedAt;
}
