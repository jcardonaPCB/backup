package com.procibernetica.blooquality.sandbox.entity;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
/**
 * Read-only entity mapping to the {@code bq_results.autodiagnosis_findings} table.
 */
@Entity
@Table(schema = "bq_results", name = "autodiagnosis_findings")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AutodiagnosisFinding {
    @Id
    @Column(name = "id", nullable = false, updatable = false)
    public Long id;
    @Column(name = "source_name")
    public String sourceName;
    @Column(name = "column_name")
    public String columnName;
    @Column(name = "finding", columnDefinition = "text")
    public String finding;
    @Column(name = "recommendation", columnDefinition = "text")
    public String recommendation;
    @Column(name = "severity")
    public String severity;
}
