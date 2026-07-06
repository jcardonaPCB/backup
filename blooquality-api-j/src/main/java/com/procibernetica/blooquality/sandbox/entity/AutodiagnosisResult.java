package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.time.OffsetDateTime;

/**
 * Read-only entity mapping to the {@code bq_results.autodiagnosis_results} table.
 * This table is populated by the AI autodiagnosis job — the API only reads it.
 *
 * <pre>
 * Table: bq_results.autodiagnosis_results
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ id                   │ bigint (PK, auto)            │ Long                     │
 * │ run_id               │ character varying            │ String                   │
 * │ source_id            │ bigint                       │ Long                     │
 * │ source_name          │ character varying            │ String                   │
 * │ analysis_date        │ timestamp with time zone     │ OffsetDateTime           │
 * │ model_used           │ character varying            │ String                   │
 * │ suggested_sodacl     │ text                         │ String                   │
 * │ overall_summary      │ text                         │ String                   │
 * │ prompt_tokens        │ integer                      │ Integer                  │
 * │ completion_tokens    │ integer                      │ Integer                  │
 * │ analysis_duration    │ double precision             │ Double                   │
 * │ rule_name            │ character varying            │ String                   │
 * │ rule_description     │ text                         │ String                   │
 * │ column_count         │ integer                      │ Integer                  │
 * │ row_count            │ bigint                       │ Long                     │
 * │ data_count           │ bigint                       │ Long                     │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * NOTE: rule_suggestions and findings were dropped from the table.
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "autodiagnosis_results")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AutodiagnosisResult {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    public Long id;

    @Column(name = "run_id", nullable = false)
    public String runId;

    @Column(name = "source_id", nullable = false)
    public Long sourceId;

    @Column(name = "source_name")
    public String sourceName;

    @Column(name = "analysis_date", nullable = false)
    public OffsetDateTime analysisDate;

    @Column(name = "model_used")
    public String modelUsed;

    @Column(name = "suggested_sodacl", columnDefinition = "text")
    public String suggestedSodacl;

    @Column(name = "overall_summary", columnDefinition = "text")
    public String overallSummary;

    @Column(name = "prompt_tokens")
    public Integer promptTokens;

    @Column(name = "completion_tokens")
    public Integer completionTokens;

    @Column(name = "analysis_duration")
    public Double analysisDuration;

    @Column(name = "rule_name")
    public String ruleName;

    @Column(name = "rule_description")
    public String ruleDescription;

    @Column(name = "column_count")
    public Integer columnCount;

    @Column(name = "row_count")
    public Long rowCount;

    @Column(name = "data_count")
    public Long dataCount;
}
