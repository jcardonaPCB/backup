package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.util.UUID;

/**
 * Read-only entity mapping to the {@code bq_results.diagnosis} table.
 * This table is populated by the Spark diagnosis job — the API only reads it.
 *
 * <p>Each row represents the diagnosis result for a single (run, rule, column) combination.
 * The {@code run_id} correlates with {@code DiagnosisControl} rows.</p>
 *
 * <pre>
 * Table: bq_results.diagnosis
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ id                   │ integer (PK, auto)           │ Integer                  │
 * │ run_id               │ uuid                         │ UUID                     │
 * │ rule_id              │ bigint                       │ Long                     │
 * │ column_name          │ text                         │ String                   │
 * │ source               │ text                         │ String                   │
 * │ passed_count         │ integer                      │ Integer                  │
 * │ failed_count         │ integer                      │ Integer                  │
 * │ invalid_count        │ integer                      │ Integer                  │
 * │ warning_count        │ integer                      │ Integer                  │
 * │ row_count            │ bigint                       │ Long                     │
 * │ failed_percent       │ double precision             │ Double                   │
 * │ outcome              │ text                         │ String                   │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "diagnosis")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DiagnosisResult {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    public Integer id;

    @Column(name = "run_id")
    @JdbcTypeCode(SqlTypes.VARCHAR)
    public UUID runId;

    @Column(name = "rule_id", nullable = false)
    public Long ruleId;

    @Column(name = "column_name", nullable = false)
    public String columnName;

    @Column(name = "source", nullable = false)
    public String source;

    @Column(name = "passed_count", nullable = false)
    public Integer passedCount;

    @Column(name = "failed_count", nullable = false)
    public Integer failedCount;

    @Column(name = "invalid_count", nullable = false)
    public Integer invalidCount;

    @Column(name = "warning_count", nullable = false)
    public Integer warningCount;

    @Column(name = "row_count", nullable = false)
    public Long rowCount;

    @Column(name = "failed_percent", nullable = false)
    public Double failedPercent;

    @Column(name = "outcome", nullable = false)
    public String outcome;

    // ===== Computed helpers =====

    /**
     * Total non-conformant count: failed + invalid + warning.
     * Matches the SQL: COALESCE(failed_count,0) + COALESCE(invalid_count,0) + COALESCE(warning_count,0)
     */
    public long getFindingsCount() {
        return (long) coalesce(failedCount) + coalesce(invalidCount) + coalesce(warningCount);
    }

    /**
     * Findings rate as decimal (0.0 to 1.0).
     * Matches the SQL: findings_count / row_count
     */
    public double getFindingsRatePercent() {
        if (rowCount == null || rowCount == 0) return 0.0;
        return (double) getFindingsCount() / rowCount;
    }

    /**
     * Strict failure rate as decimal (0.0 to 1.0).
     * Matches the SQL: failed_count / row_count
     */
    public double getFailedRate() {
        if (rowCount == null || rowCount == 0) return 0.0;
        return (double) coalesce(failedCount) / rowCount;
    }

    /**
     * Severity level based on failure rate thresholds.
     * Matches the SQL CASE expression.
     */
    public String getSeverityLevel() {
        if (rowCount == null || rowCount == 0) return "None";
        double pct = coalesce(failedCount) * 100.0 / rowCount;
        if (pct >= 50) return "Alto";
        if (pct >= 10) return "Medio";
        if (pct > 0) return "Bajo";
        return "None";
    }

    private static int coalesce(Integer val) {
        return val != null ? val : 0;
    }
}

