package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

/**
 * Read-only entity mapping to the {@code bq_results.autodiagnosis_failed_samples} table.
 * Each row is a sample value that failed a specific autodiagnosis rule check.
 *
 * <pre>
 * Table: bq_results.autodiagnosis_failed_samples
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ id                   │ bigint (PK, auto)            │ Long                     │
 * │ detail_id            │ bigint                       │ Long                     │
 * │ run_id               │ text                         │ String                   │
 * │ sample_value         │ text                         │ String                   │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "autodiagnosis_failed_samples")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AutodiagnosisFailedSample {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    public Long id;

    @Column(name = "detail_id")
    public Long detailId;

    @Column(name = "run_id")
    public String runId;

    @Column(name = "sample_value")
    public String sampleValue;
}

