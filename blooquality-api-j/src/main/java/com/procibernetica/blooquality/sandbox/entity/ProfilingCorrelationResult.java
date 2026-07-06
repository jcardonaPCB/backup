package com.procibernetica.blooquality.sandbox.entity;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
/**
 * Read-only entity mapping to the {@code bq_results.profiling_correlation_results} table.
 * Each row represents the Pearson correlation between two columns within a profiling run.
 *
 * <pre>
 * Table: bq_results.profiling_correlation_results
 * PK: (run_id, column_a, column_b)
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "profiling_correlation_results")
@IdClass(ProfilingCorrelationResultId.class)
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ProfilingCorrelationResult {
    @Id
    @Column(name = "run_id", nullable = false, updatable = false)
    public String runId;
    @Id
    @Column(name = "column_a", nullable = false, updatable = false)
    public String columnA;
    @Id
    @Column(name = "column_b", nullable = false, updatable = false)
    public String columnB;
    @Column(name = "pearson_r")
    public Double pearsonR;
    @Column(name = "abs_r")
    public Double absR;
}
