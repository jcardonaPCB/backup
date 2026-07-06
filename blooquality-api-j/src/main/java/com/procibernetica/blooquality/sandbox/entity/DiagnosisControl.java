package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Read-only entity mapping to the {@code bq_results.d_control} table.
 * This table is populated by the Spark diagnosis job — the API only reads it.
 *
 * <p>Each row represents one diagnosis scan run. The {@code run_id} is the primary key
 * and is used to correlate with {@code DiagnosisResult} rows.</p>
 *
 * <pre>
 * Table: bq_results.d_control
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ run_id               │ uuid (PK)                    │ UUID                     │
 * │ timestamp            │ timestamp with time zone     │ OffsetDateTime           │
 * │ data_source_name     │ text                         │ String                   │
 * │ scan_results         │ text (JSON)                  │ String                   │
 * │ has_errors           │ text                         │ String                   │
 * │ has_warnings         │ text                         │ String                   │
 * │ has_failures         │ text                         │ String                   │
 * │ total_checks         │ text                         │ String                   │
 * │ total_failed         │ text                         │ String                   │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "d_control")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DiagnosisControl {

    @Id
    @Column(name = "run_id", nullable = false, updatable = false)
    public UUID runId;

    @Column(name = "timestamp")
    public OffsetDateTime timestamp;

    @Column(name = "data_source_name")
    public String dataSourceName;

    @Column(name = "scan_results", columnDefinition = "text")
    public String scanResults;

    @Column(name = "has_errors")
    public String hasErrors;

    @Column(name = "has_warnings")
    public String hasWarnings;

    @Column(name = "has_failures")
    public String hasFailures;

    @Column(name = "total_checks")
    public String totalChecks;

    @Column(name = "total_failed")
    public String totalFailed;
}

