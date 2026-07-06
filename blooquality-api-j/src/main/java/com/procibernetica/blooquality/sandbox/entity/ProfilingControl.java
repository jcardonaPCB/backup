package com.procibernetica.blooquality.sandbox.entity;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Read-only entity mapping to the {@code bq_results.p_control} table.
 * This table is populated by the Spark profiling job — the API only reads it.
 *
 * <p>Each row represents one profiling run. The {@code run_id} is the primary key
 * and is used to correlate with {@code ProfilingResult} rows.</p>
 *
 * <pre>
 * Table: bq_results.p_control
 * ┌──────────────────────┬──────────────────────────────┬──────────────────────────┐
 * │ Column               │ PostgreSQL Type              │ Java Type                │
 * ├──────────────────────┼──────────────────────────────┼──────────────────────────┤
 * │ run_id               │ uuid (PK)                    │ UUID                     │
 * │ profiling_date       │ timestamp with time zone     │ OffsetDateTime           │
 * │ table_name           │ text                         │ String                   │
 * │ profiling_time       │ double precision             │ Double                   │
 * │ spark_app_id         │ text                         │ String                   │
 * │ column_count         │ integer                      │ Integer                  │
 * │ row_count            │ bigint                       │ Long                     │
 * │ data_count           │ bigint                       │ Long                     │
 * │ soda_checks_passed   │ integer                      │ Integer                  │
 * │ soda_checks_total    │ integer                      │ Integer                  │
 * └──────────────────────┴──────────────────────────────┴──────────────────────────┘
 * </pre>
 */
@Entity
@Table(schema = "bq_results", name = "p_control")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ProfilingControl {

    @Id
    @Column(name = "run_id", nullable = false, updatable = false)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    public UUID runId;

    @Column(name = "profiling_date")
    public OffsetDateTime profilingDate;

    @Column(name = "table_name")
    public String tableName;

    @Column(name = "profiling_time")
    public Double profilingTime;

    @Column(name = "spark_app_id")
    public String sparkAppId;

    @Column(name = "column_count")
    public Integer columnCount;

    @Column(name = "row_count")
    public Long rowCount;

    @Column(name = "data_count")
    public Long dataCount;

    @Column(name = "soda_checks_passed")
    public Integer sodaChecksPassed;

    @Column(name = "soda_checks_total")
    public Integer sodaChecksTotal;

    @Column(name = "general_quality")
    public Double generalQuality;
}


