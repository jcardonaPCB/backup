package com.procibernetica.blooquality.entity.tokens;

import com.procibernetica.blooquality.entity.internal.JobType;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Insert-only audit ledger of every token movement (CREDIT or DEBIT).
 * No {@code tenant_id} column needed — each tenant has its own isolated DB.
 * {@code jobType} is nullable because CREDIT transactions are not tied to a job.
 */
@Entity
@Table(schema = "bq_internal", name = "token_transactions")
@AllArgsConstructor
@NoArgsConstructor
@Builder(toBuilder = true)
@Getter
@Setter
public class TokenTransaction {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long id;

    /** Kubernetes SparkApplication name — null for manual credits. */
    @Column
    public String jobName;

    /** Null for CREDIT transactions that are not tied to a specific job type. */
    @Enumerated(EnumType.STRING)
    @Column(nullable = true)
    public JobType jobType;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    public TransactionTypeEnum transactionType;

    @Column(nullable = false, precision = 18, scale = 4)
    public BigDecimal amount;

    @Column(nullable = false, precision = 18, scale = 4)
    public BigDecimal balanceAfter;

    @Column(columnDefinition = "text")
    public String description;

    /** Raw CPU resource consumed by the Spark job — null for CREDIT transactions. */
    @Column(nullable = true)
    public Long cpuMillicoreSeconds;

    /** Raw memory resource consumed by the Spark job — null for CREDIT transactions. */
    @Column(nullable = true, precision = 18, scale = 4)
    public BigDecimal memMibSeconds;

    /** Wall-clock duration of the Spark job in seconds — null for CREDIT transactions. */
    @Column(nullable = true)
    public Long durationSeconds;

    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    public Instant createdAt;
}
