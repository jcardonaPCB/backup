package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

/**
 * Read-only entity mapping to the {@code bq_results.autodiagnosis_details} table.
 * This table is populated by the AI autodiagnosis job — the API only reads it.
 *
 * <p>Each row represents the autodiagnosis detail for a single (run, rule, column) combination.</p>
 *
 * <pre>
 * Table: bq_results.autodiagnosis_details
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ id                   │ bigint (PK, auto)            │ Long                     │
 * │ run_id               │ text                         │ String                   │
 * │ source_id            │ bigint                       │ Long                     │
 * │ source_name          │ text                         │ String                   │
 * │ column_name          │ text                         │ String                   │
 * │ rule_id              │ text                         │ String                   │
 * │ rule_name            │ text                         │ String                   │
 * │ failed_count         │ integer                      │ Integer                  │
 * │ failed_percent       │ double precision             │ Double                   │
 * │ outcome              │ text                         │ String                   │
 * │ dimension            │ text                         │ String                   │
 * │ severity             │ text                         │ String                   │
 * │ check_expression     │ text                         │ String                   │
 * │ rationale            │ text                         │ String                   │
 * │ ai_summary           │ text                         │ String                   │
 * │ ai_confidence        │ text                         │ String                   │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * NOTE: failed_value was dropped from the table.
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "autodiagnosis_details")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AutodiagnosisDetail {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    public Long id;

    @Column(name = "run_id", nullable = false)
    public String runId;

    @Column(name = "source_id")
    public Long sourceId;

    @Column(name = "source_name")
    public String sourceName;

    @Column(name = "column_name")
    public String columnName;

    @Column(name = "rule_id", nullable = false)
    public String ruleId;

    @Column(name = "rule_name")
    public String ruleName;

    @Column(name = "failed_count", nullable = false)
    public Integer failedCount;

    @Column(name = "failed_percent", nullable = false)
    public Double failedPercent;

    @Column(name = "outcome", nullable = false)
    public String outcome;

    @Column(name = "dimension")
    public String dimension;

    @Column(name = "severity")
    public String severity;

    @Column(name = "check_expression")
    public String checkExpression;

    @Column(name = "rationale")
    public String rationale;

    @Column(name = "ai_summary")
    public String aiSummary;

    @Column(name = "ai_confidence")
    public String aiConfidence;
}
