package com.procibernetica.blooquality.sandbox.service.process;

import com.procibernetica.blooquality.sandbox.dto.response.ChartType;
import com.procibernetica.blooquality.sandbox.dto.response.ProfilingChartResponse;
import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisDetail;
import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisFailedSample;
import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisFinding;
import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisResult;
import com.procibernetica.blooquality.sandbox.entity.ProfilingControl;
import com.procibernetica.blooquality.sandbox.entity.ProfilingCorrelationResult;
import com.procibernetica.blooquality.sandbox.repository.AutodiagnosisDetailRepository;
import com.procibernetica.blooquality.sandbox.repository.AutodiagnosisFailedSampleRepository;
import com.procibernetica.blooquality.sandbox.repository.AutodiagnosisFindingRepository;
import com.procibernetica.blooquality.sandbox.repository.AutodiagnosisResultRepository;
import com.procibernetica.blooquality.sandbox.repository.ProfilingControlRepository;
import com.procibernetica.blooquality.sandbox.repository.ProfilingCorrelationResultRepository;
import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;

import java.util.*;
import java.util.stream.Collectors;

/**
 * Sandbox-specific autodiagnosis results service.
 * Reads from {@code bq_results.autodiagnosis_details} filtered by user UUID.
 * Returns an empty list when results are not yet available (job still running).
 */
@ApplicationScoped
@JBossLog
public class SandboxAutodiagnosisService {

    @Inject
    SandboxContext sandboxContext;

    @Inject
    AutodiagnosisDetailRepository autodiagnosisDetailRepository;

    @Inject
    AutodiagnosisResultRepository autodiagnosisResultRepository;

    @Inject
    ProfilingControlRepository profilingControlRepository;

    @Inject
    AutodiagnosisFailedSampleRepository autodiagnosisFailedSampleRepository;

    @Inject
    AutodiagnosisFindingRepository autodiagnosisFindingRepository;

    @Inject
    ProfilingCorrelationResultRepository profilingCorrelationResultRepository;

    /**
     * Fetch autodiagnosis results for the current sandbox user.
     * Returns an empty list if no results are available yet (no errors thrown).
     *
     * @return list of chart objects, or empty list if not ready
     */
    public List<ProfilingChartResponse> getAutodiagnosisResults() {
        String userUuid = sandboxContext.getUserUuid();
        String uuidPart = userUuid.replace("-", "");

        List<AutodiagnosisDetail> details = autodiagnosisDetailRepository
                .find("sourceName LIKE ?1", "%_" + uuidPart)
                .list();

        if (details.isEmpty()) {
            return List.of();
        }

        List<AutodiagnosisResult> results = autodiagnosisResultRepository
                .find("sourceName LIKE ?1", "%_" + uuidPart)
                .list();

        if (results.isEmpty()) {
            return List.of();
        }

        ProfilingControl control = profilingControlRepository
                .find("tableName LIKE ?1", Sort.descending("profilingDate"), "%_" + uuidPart)
                .firstResult();

        if (control == null) {
            return List.of();
        }

        // Collect run_ids from details for filtering related tables
        List<String> runIds = details.stream()
                .map(d -> d.runId)
                .filter(Objects::nonNull)
                .distinct()
                .collect(Collectors.toList());

        List<AutodiagnosisFailedSample> failedSamples = runIds.isEmpty()
                ? List.of()
                : autodiagnosisFailedSampleRepository
                        .find("runId IN ?1", runIds)
                        .list();

        List<AutodiagnosisFinding> findings = autodiagnosisFindingRepository
                .find("sourceName LIKE ?1", "%_" + uuidPart)
                .list();

        List<ProfilingCorrelationResult> correlations = runIds.isEmpty()
                ? List.of()
                : profilingCorrelationResultRepository
                        .find("runId IN ?1", runIds)
                        .list();

        return buildCharts(details, results, control, failedSamples, findings, correlations);
    }

    private List<ProfilingChartResponse> buildCharts(
            List<AutodiagnosisDetail> details,
            List<AutodiagnosisResult> results,
            ProfilingControl control,
            List<AutodiagnosisFailedSample> failedSamples,
            List<AutodiagnosisFinding> findings,
            List<ProfilingCorrelationResult> correlations) {

        var charts = new ArrayList<ProfilingChartResponse>();

        // 1. Fallas en las distribucion — pie
        var failureDistribution = details.stream()
                .collect(Collectors.groupingBy(d -> d.columnName != null ? d.columnName : "N/A",
                        Collectors.summingLong(d -> d.failedCount != null ? d.failedCount : 0)))
                .entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .map(e -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("column_name", e.getKey());
                    m.put("failed_count", e.getValue());
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Fallas en las distribucion")
                .chartType(ChartType.PIE)
                .data(failureDistribution)
                .build());

        // 2. Porcentaje promedio de fallas — numeric
        double avgFailedPercent = details.stream()
                .filter(d -> d.failedPercent != null)
                .mapToDouble(d -> d.failedPercent)
                .average()
                .orElse(0.0) / 100.0;
        charts.add(ProfilingChartResponse.builder()
                .chartName("Porcentaje promedio de fallas")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", avgFailedPercent * 100.0))
                .build());

        // 3. Total de reglas aplicadas — numeric
        long distinctRules = details.stream()
                .map(d -> d.checkExpression)
                .filter(Objects::nonNull)
                .distinct()
                .count();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Total de reglas aplicadas")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", distinctRules))
                .build());

        // 4. Porcentaje de fallos por columnas — bar
        var failureByColumn = details.stream()
                .filter(d -> d.columnName != null && d.severity != null && d.failedPercent != null)
                .collect(Collectors.groupingBy(
                        d -> d.columnName + "|" + d.severity,
                        Collectors.averagingDouble(d -> d.failedPercent)))
                .entrySet().stream()
                .sorted(Map.Entry.<String, Double>comparingByValue().reversed())
                .map(e -> {
                    String[] parts = e.getKey().split("\\|", 2);
                    var m = new LinkedHashMap<String, Object>();
                    m.put("column_name", parts[0]);
                    m.put("severity", parts[1]);
                    m.put("failed_percent", round(e.getValue()));
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Porcentaje de fallos por columnas")
                .chartType(ChartType.BAR)
                .data(failureByColumn)
                .build());

        // 5. Conteo Fallas — SUM(failed_count) — numeric
        long totalFailedCount = details.stream()
                .mapToLong(d -> d.failedCount != null ? d.failedCount : 0)
                .sum();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Conteo Fallas")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", totalFailedCount))
                .build());

        // 6. Detalles autodiagnostico — table (updated columns, failed_value removed)
        var autodiagTable = details.stream()
                .limit(100000)
                .map(d -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("id", d.id);
                    m.put("nombre_columna", d.columnName);
                    m.put("conteo_fallas", d.failedCount);
                    m.put("porcentaje_fallas", d.failedPercent);
                    m.put("dimension", d.dimension);
                    m.put("severidad", d.severity);
                    m.put("expresion_verificacion", d.checkExpression);
                    m.put("racionalidad", d.rationale);
                    m.put("resumen_ia", d.aiSummary);
                    m.put("confianza_ia", d.aiConfidence);
                    m.put("nombre_regla", d.ruleName);
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Detalles autodiagnostico")
                .chartType(ChartType.TABLE)
                .data(autodiagTable)
                .build());

        // 7. Resultados autodiagnostico — table (rule_suggestions & findings removed)
        var autodiagTableResults = results.stream()
                .limit(100000)
                .map(r -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("conteo_columnas", r.columnCount);
                    m.put("conteo_filas", r.rowCount);
                    m.put("conteo_datos", r.dataCount);
                    m.put("run_id", r.runId);
                    m.put("nombre_regla", r.ruleName);
                    m.put("descripcion_regla", r.ruleDescription);
                    m.put("id_fuente", r.sourceId);
                    m.put("duracion_analisis", r.analysisDuration);
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Resultados autodiagnostico")
                .chartType(ChartType.TABLE)
                .data(autodiagTableResults)
                .build());

        // 8. Fallos en muestras — table (new)
        var failedSamplesTable = failedSamples.stream()
                .limit(1000)
                .map(s -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("id", s.id);
                    m.put("detail_id", s.detailId);
                    m.put("run_id", s.runId);
                    m.put("valor_muestra", s.sampleValue);
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Fallos en muestras")
                .chartType(ChartType.TABLE)
                .data(failedSamplesTable)
                .build());

        // 9. Hallazgos — table (new)
        var hallazgosTable = findings.stream()
                .limit(1000)
                .map(f -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("nombre_fuente", f.sourceName);
                    m.put("nombre_columna", f.columnName);
                    m.put("hallazgo", f.finding);
                    m.put("recomendacion", f.recommendation);
                    m.put("severidad", f.severity);
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Hallazgos")
                .chartType(ChartType.TABLE)
                .data(hallazgosTable)
                .build());

        // 10. Correlación de columnas — table (new)
        var correlacionTable = correlations.stream()
                .limit(1000)
                .map(c -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("run_id", c.runId);
                    m.put("columna_a", c.columnA);
                    m.put("columna_b", c.columnB);
                    m.put("pearson_r", c.pearsonR);
                    m.put("abs_r", c.absR);
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Correlación de columnas")
                .chartType(ChartType.TABLE)
                .data(correlacionTable)
                .build());

        // 11. Cant. Valores analizados — numeric
        charts.add(ProfilingChartResponse.builder()
                .chartName("Cant. Valores analizados")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", control.dataCount))
                .build());

        return charts;
    }

    private static double round(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}

