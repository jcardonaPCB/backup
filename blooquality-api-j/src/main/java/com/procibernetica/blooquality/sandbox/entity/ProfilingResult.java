package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.util.UUID;

/**
 * Read-only entity mapping to the {@code bq_results.profiling_results} table.
 * This table is populated by the Spark profiling job — the API only reads it.
 *
 * <p>Each row represents the profiling statistics for a single column within a
 * profiling run. The composite key is ({@code runId}, {@code columnName}).</p>
 *
 * <pre>
 * Table: bq_results.profiling_results
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ run_id               │ uuid (PK)                    │ UUID                     │
 * │ column_name          │ text (PK)                    │ String                   │
 * │ data_type            │ text                         │ String                   │
 * │ null_count           │ bigint                       │ Long                     │
 * │ distinct_count       │ bigint                       │ Long                     │
 * │ min_value            │ text                         │ String                   │
 * │ max_value            │ text                         │ String                   │
 * │ mean                 │ double precision             │ Double                   │
 * │ std_deviation        │ double precision             │ Double                   │
 * │ sum                  │ double precision             │ Double                   │
 * │ q1                   │ double precision             │ Double                   │
 * │ median               │ double precision             │ Double                   │
 * │ q3                   │ double precision             │ Double                   │
 * │ iqr                  │ double precision             │ Double                   │
 * │ nan_count            │ bigint                       │ Long                     │
 * │ min_length           │ integer                      │ Integer                  │
 * │ max_length           │ integer                      │ Integer                  │
 * │ outlier_count        │ bigint                       │ Long                     │
 * │ dama_completeness    │ double precision             │ Double                   │
 * │ dama_uniqueness      │ double precision             │ Double                   │
 * │ dama_validity        │ double precision             │ Double                   │
 * │ dama_timeliness      │ double precision             │ Double                   │
 * │ dama_reasonability   │ double precision             │ Double                   │
 * │ dama_consistency     │ double precision             │ Double                   │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "profiling_results")
@IdClass(ProfilingResultId.class)
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ProfilingResult {

    @Id
    @Column(name = "run_id", nullable = false, updatable = false)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    public UUID runId;

    @Id
    @Column(name = "column_name", nullable = false, updatable = false)
    public String columnName;

    @Column(name = "data_type")
    public String dataType;

    @Column(name = "null_count")
    public Long nullCount;

    @Column(name = "distinct_count")
    public Long distinctCount;

    @Column(name = "min_value")
    public String minValue;

    @Column(name = "max_value")
    public String maxValue;

    @Column(name = "mean")
    public Double mean;

    @Column(name = "std_deviation")
    public Double stdDeviation;

    @Column(name = "sum")
    public Double sum;

    @Column(name = "q1")
    public Double q1;

    @Column(name = "median")
    public Double median;

    @Column(name = "q3")
    public Double q3;

    @Column(name = "iqr")
    public Double iqr;

    @Column(name = "nan_count")
    public Long nanCount;

    @Column(name = "min_length")
    public Integer minLength;

    @Column(name = "max_length")
    public Integer maxLength;

    @Column(name = "outlier_count")
    public Long outlierCount;

    @Column(name = "dama_completeness")
    public Double damaCompleteness;

    @Column(name = "dama_uniqueness")
    public Double damaUniqueness;

    @Column(name = "dama_validity")
    public Double damaValidity;

    @Column(name = "dama_timeliness")
    public Double damaTimeliness;

    @Column(name = "dama_reasonability")
    public Double damaReasonability;

    @Column(name = "dama_consistency")
    public Double damaConsistency;

    @Column(name = "positive_ratio")
    public Double positiveRatio;

    @Column(name = "legit_count")
    public Long legitCount;

    @Column(name = "nulllike_count")
    public Long nulllikeCount;

    @Column(name = "legit_ratio")
    public Double legitRatio;

    @Column(name = "weekday_ratio")
    public Double weekdayRatio;

    @Column(name = "entropy_score")
    public Double entropyScore;

    // ===== Computed helpers =====

    /**
     * Computes the overall column quality score as the average of the 6 DAMA dimensions.
     * Null dimensions are treated as 0 (matching the Superset COALESCE behavior).
     *
     * <pre>
     * column_score = (COALESCE(completeness,0) + COALESCE(uniqueness,0) +
     *                 COALESCE(validity,0) + COALESCE(timeliness,0) +
     *                 COALESCE(reasonability,0) + COALESCE(consistency,0)) / 6
     * </pre>
     */
    public double getColumnScore() {
        return (coalesce(damaCompleteness) + coalesce(damaUniqueness) +
                coalesce(damaValidity) + coalesce(damaTimeliness) +
                coalesce(damaReasonability) + coalesce(damaConsistency)) / 6.0;
    }

    private static double coalesce(Double val) {
        return val != null ? val : 0.0;
    }
}

