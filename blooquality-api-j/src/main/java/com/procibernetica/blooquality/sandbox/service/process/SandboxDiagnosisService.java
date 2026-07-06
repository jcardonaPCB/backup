package com.procibernetica.blooquality.sandbox.service.process;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.dto.notebooks.NotebookConfig;
import com.procibernetica.blooquality.entity.internal.rule.Rule;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.k8s.SparkApplicationSpec;
import com.procibernetica.blooquality.k8s.SparkApplicationStatus;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.sandbox.dto.response.ChartType;
import com.procibernetica.blooquality.sandbox.dto.response.ProfilingChartResponse;
import com.procibernetica.blooquality.sandbox.entity.DiagnosisControl;
import com.procibernetica.blooquality.sandbox.entity.DiagnosisResult;
import com.procibernetica.blooquality.sandbox.repository.DiagnosisControlRepository;
import com.procibernetica.blooquality.sandbox.repository.DiagnosisResultRepository;
import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import com.procibernetica.blooquality.sandbox.service.SandboxSourceService;
import com.procibernetica.blooquality.service.gcp.StorageService;
import io.fabric8.kubernetes.api.model.ObjectMeta;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.dsl.NonDeletingOperation;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;

import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Sandbox-specific diagnosis service. Uses SandboxContext instead of SecurityIdentity.
 * Only supports DIAGNOSIS (no remediation in sandbox).
 */
@ApplicationScoped
@JBossLog
public class SandboxDiagnosisService {

    @Inject
    SandboxContext sandboxContext;

    @Inject
    SandboxSourceService sandboxSourceService;

    @Inject
    RuleRepository ruleRepository;

    @Inject
    StorageService storageService;

    @Inject
    JobsConfig config;

    @Inject
    SandboxConfig sandboxConfig;

    @Inject
    KubernetesClient k8s;

    @Inject
    DiagnosisControlRepository diagnosisControlRepository;

    @Inject
    DiagnosisResultRepository diagnosisResultRepository;

    // ===== Diagnosis results endpoint logic =====

    /**
     * Fetch diagnosis results for the current sandbox user and build chart data.
     * <p>
     * Flow:
     * 1. Get user UUID from SandboxContext
     * 2. Query {@code bq_results.diagnosis} via {@link DiagnosisResultRepository}
     *    to find rows whose {@code source} column contains the user UUID
     * 3. Determine the most recent {@code run_id} by joining with {@code d_control.timestamp}
     * 4. Query {@code bq_results.d_control} for that run_id (timestamp, metadata)
     * 5. Look up rule names/dimensions from {@link RuleRepository}
     * 6. Compute all 13 charts from the entity data and return them
     *
     * @return list of chart objects ready for frontend consumption
     */
    public List<ProfilingChartResponse> getDiagnosisResults() {
        String userUuid = sandboxContext.getUserUuid();
        String uuidPart = userUuid.replace("-", "");

        // Step 1: Find all diagnosis rows for this user's source table (contains UUID suffix)
        List<DiagnosisResult> allUserResults = diagnosisResultRepository
                .find("source LIKE ?1", "%_" + uuidPart)
                .list();

        if (allUserResults.isEmpty()) {
            return List.of();
        }

        // Step 2: Get distinct run_ids and find the most recent one via d_control timestamp
        var runIds = allUserResults.stream().map(r -> r.runId).distinct().toList();

        DiagnosisControl control = diagnosisControlRepository
                .find("runId IN ?1", Sort.descending("timestamp"), runIds)
                .firstResult();

        // Step 3: Filter results to only the most recent run
        List<DiagnosisResult> results;
        if (control != null) {
            UUID latestRunId = control.runId;
            results = allUserResults.stream()
                    .filter(r -> latestRunId.equals(r.runId))
                    .toList();
        } else {
            // Fallback: d_control row not found yet — use all results from the first run_id found
            UUID fallbackRunId = allUserResults.getFirst().runId;
            results = allUserResults.stream()
                    .filter(r -> fallbackRunId.equals(r.runId))
                    .toList();
        }

        // Step 4: Build rule lookup map (ruleId → Rule) for name/dimension
        var ruleIds = results.stream().map(r -> r.ruleId).distinct().toList();
        Map<Long, Rule> ruleMap = ruleRepository.find("id IN ?1", ruleIds).stream()
                .collect(Collectors.toMap(r -> r.id, Function.identity(), (a, b) -> a));

        // Step 5: Build all charts
        return buildDiagnosisCharts(control, results, ruleMap);
    }

    // ===== Diagnosis chart builders =====

    /**
     * Builds all 13 diagnosis dashboard charts matching the production Superset dashboard.
     * <p>
     * Resumen ejecutivo tab:
     * 1. Top 10 hallazgos por fuente (PIE)
     * 2. Reglas con hallazgos (NUMERIC)
     * 3. Reglas ejecutadas (NUMERIC)
     * 4. Conformidad (NUMERIC — percentage)
     * 5. Cantidad de Hallazgos (NUMERIC)
     * 6. Registros evaluados (NUMERIC)
     * 7. Resultados diagnóstico (TABLE)
     * <p>
     * Análisis de campos tab:
     * 8. Porcentaje de hallazgos por dimensión a lo largo del tiempo (LINEAR)
     * 9. Detalle de registros por fecha de análisis (BAR)
     * 10. Concentración de hallazgos por regla (BAR)
     * 11. Cantidad de hallazgos por campo (BAR)
     * 12. Porcentaje de hallazgos por dimensión (PIE)
     * 13. Concentración de hallazgos por dimensión y campo (BAR — stacked)
     */
    private List<ProfilingChartResponse> buildDiagnosisCharts(
            DiagnosisControl control,
            List<DiagnosisResult> results,
            Map<Long, Rule> ruleMap) {

        var charts = new ArrayList<ProfilingChartResponse>();

        // ===== Resumen ejecutivo =====

        // 1. Top 10 hallazgos por fuente — GROUP BY source, SUM(findings_count), LIMIT 10 — PIE
        var top10Sources = results.stream()
                .collect(Collectors.groupingBy(r -> r.source, Collectors.summingLong(DiagnosisResult::getFindingsCount)))
                .entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .limit(10)
                .map(e -> mapOf("fuente", e.getKey(), "findings_count", e.getValue()))
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Top 10 hallazgos por fuente")
                .chartType(ChartType.PIE)
                .data(top10Sources)
                .build());

        // 2. Reglas con hallazgos — COUNT(DISTINCT rule_id) WHERE findings > 0 — NUMERIC
        long rulesWithFindings = results.stream()
                .filter(r -> r.getFindingsCount() > 0)
                .map(r -> r.ruleId)
                .distinct()
                .count();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Reglas con hallazgos")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", rulesWithFindings))
                .build());

        // 3. Reglas ejecutadas — COUNT(DISTINCT rule_id) — NUMERIC
        long rulesExecuted = results.stream().map(r -> r.ruleId).distinct().count();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Reglas ejecutadas")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", rulesExecuted))
                .build());

        // 4. Conformidad — SUM(passed_count) / SUM(row_count) — NUMERIC (as percentage)
        long totalPassed = results.stream().mapToLong(r -> r.passedCount != null ? r.passedCount : 0).sum();
        long totalRows = results.stream().mapToLong(r -> r.rowCount != null ? r.rowCount : 0).sum();
        double conformity = totalRows > 0 ? round((double) totalPassed / totalRows * 100.0) : 0.0;
        charts.add(ProfilingChartResponse.builder()
                .chartName("Conformidad")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", conformity + "%"))
                .build());

        // 5. Cantidad de Hallazgos — SUM(failed + invalid + warning) — NUMERIC
        long totalFindings = results.stream().mapToLong(DiagnosisResult::getFindingsCount).sum();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Cantidad de Hallazgos")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", totalFindings))
                .build());

        // 6. Registros evaluados — SUM(row_count) — NUMERIC
        charts.add(ProfilingChartResponse.builder()
                .chartName("Registros evaluados")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", totalRows))
                .build());

        // 7. Resultados diagnóstico — TABLE
        //    Columns: marcador_tiempo, fuente, nombre_columna, cantidad_hallazgos,
        //             cantidad_sin_hallazos, cantidad_filas, nivel_severidad, porcentaje_error
        String timestamp = control != null && control.timestamp != null
                ? control.timestamp.format(DateTimeFormatter.ISO_LOCAL_DATE_TIME)
                : "";
        var diagnosticResults = results.stream()
                .map(r -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("marcador_tiempo", timestamp);
                    m.put("fuente", r.source);
                    m.put("nombre_columna", r.columnName);
                    m.put("cantidad_hallazgos", r.failedCount != null ? r.failedCount : 0);
                    m.put("cantidad_sin_hallazos", r.passedCount != null ? r.passedCount : 0);
                    m.put("cantidad_filas", r.rowCount != null ? r.rowCount : 0);
                    m.put("nivel_severidad", r.getSeverityLevel());
                    m.put("porcentaje_error", round(r.getFailedRate() * 100.0) + "%");
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Resultados diagnóstico")
                .chartType(ChartType.TABLE)
                .data(diagnosticResults)
                .build());

        // ===== Análisis de campos =====

        // 8. Porcentaje de hallazgos por dimensión a lo largo del tiempo — LINEAR
        //    DATE_TRUNC('day', timestamp), rule_dimension, AVG(findings_rate_percent)
        //    In sandbox (single run), we group by dimension and return the timestamp.
        var findingsByDimension = groupByDimension(results, ruleMap, DiagnosisResult::getFindingsRatePercent);
        var dimensionTimeSeries = findingsByDimension.entrySet().stream()
                .map(e -> mapOf(
                        "timestamp", timestamp,
                        "rule_dimension", e.getKey(),
                        "porcentaje_de_hallazgos", round(e.getValue() * 100.0)
                ))
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Porcentaje de hallazgos por dimensión a lo largo del tiempo")
                .chartType(ChartType.LINEAR)
                .data(dimensionTimeSeries)
                .build());

        // 9. Detalle de registros por fecha de análisis — BAR
        //    SUM(failed_count) vs SUM(passed_count) grouped by date
        charts.add(ProfilingChartResponse.builder()
                .chartName("Detalle de registros por fecha de análisis")
                .chartType(ChartType.BAR)
                .data(List.of(mapOf(
                        "marcador_tiempo", timestamp,
                        "cantidad_hallazgos", totalFindings,
                        "cantidad_sin_hallazgos", totalPassed
                )))
                .build());

        // 10. Concentración de hallazgos por regla — BAR
        //     rule_name, SUM(findings_count)
        var findingsByRule = results.stream()
                .collect(Collectors.groupingBy(r -> r.ruleId, Collectors.summingLong(DiagnosisResult::getFindingsCount)))
                .entrySet().stream()
                .sorted(Map.Entry.<Long, Long>comparingByValue().reversed())
                .map(e -> {
                    Rule rule = ruleMap.get(e.getKey());
                    String ruleName = rule != null ? rule.name : "Rule #" + e.getKey();
                    return mapOf("rule_name", ruleName, "hallazgos_por_regla", e.getValue());
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Concentración de hallazgos por regla")
                .chartType(ChartType.BAR)
                .data(findingsByRule)
                .build());

        // 11. Cantidad de hallazgos por campo — BAR
        //     field_name, SUM(findings_count) ORDER BY DESC
        var findingsByField = results.stream()
                .collect(Collectors.groupingBy(r -> r.columnName, Collectors.summingLong(DiagnosisResult::getFindingsCount)))
                .entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .map(e -> mapOf("field_name", e.getKey(), "findings_count", e.getValue()))
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Cantidad de hallazgos por campo")
                .chartType(ChartType.BAR)
                .data(findingsByField)
                .build());

        // 12. Porcentaje de hallazgos por dimensión — PIE
        //     rule_dimension, AVG(findings_rate_percent)
        var dimensionPie = findingsByDimension.entrySet().stream()
                .sorted(Map.Entry.<String, Double>comparingByValue().reversed())
                .map(e -> mapOf("rule_dimension", e.getKey(), "porcentaje_de_hallazgos", round(e.getValue() * 100.0)))
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Porcentaje de hallazgos por dimensión")
                .chartType(ChartType.PIE)
                .data(dimensionPie)
                .build());

        // 13. Concentración de hallazgos por dimensión y campo — BAR (stacked)
        //     rule_dimension, field_name, SUM(findings_count)
        var dimensionFieldFindings = results.stream()
                .collect(Collectors.groupingBy(
                        r -> {
                            Rule rule = ruleMap.get(r.ruleId);
                            return rule != null && rule.dimension != null ? rule.dimension.name() : "UNKNOWN";
                        },
                        Collectors.groupingBy(r -> r.columnName, Collectors.summingLong(DiagnosisResult::getFindingsCount))
                ));
        var dimensionFieldList = new ArrayList<Map<String, Object>>();
        dimensionFieldFindings.forEach((dim, fieldMap) ->
                fieldMap.entrySet().stream()
                        .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                        .forEach(e -> dimensionFieldList.add(mapOf(
                                "rule_dimension", dim,
                                "field_name", e.getKey(),
                                "findings_count", e.getValue()
                        )))
        );
        charts.add(ProfilingChartResponse.builder()
                .chartName("Concentración de hallazgos por dimensión y campo")
                .chartType(ChartType.BAR)
                .data(dimensionFieldList)
                .build());

        return charts;
    }

    // ===== Utility methods =====

    /**
     * Groups results by rule dimension and computes AVG of a given metric.
     */
    private Map<String, Double> groupByDimension(
            List<DiagnosisResult> results,
            Map<Long, Rule> ruleMap,
            Function<DiagnosisResult, Double> metricGetter) {

        return results.stream()
                .collect(Collectors.groupingBy(
                        r -> {
                            Rule rule = ruleMap.get(r.ruleId);
                            return rule != null && rule.dimension != null ? rule.dimension.name() : "UNKNOWN";
                        },
                        Collectors.averagingDouble(r -> metricGetter.apply(r))
                ));
    }

    private static Map<String, Object> mapOf(String k1, Object v1, String k2, Object v2) {
        var m = new LinkedHashMap<String, Object>();
        m.put(k1, v1);
        m.put(k2, v2);
        return m;
    }

    private static Map<String, Object> mapOf(String k1, Object v1, String k2, Object v2, String k3, Object v3) {
        var m = new LinkedHashMap<String, Object>();
        m.put(k1, v1);
        m.put(k2, v2);
        m.put(k3, v3);
        return m;
    }

    private static double round(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    public void runDiagnosis(Long sourceId) {
        String userUuid = sandboxContext.getUserUuid();
        String tenant = sandboxContext.getTenantId();

        var source = sandboxSourceService.getSandboxSource(sourceId, userUuid);

        checkNoRunningJob(userUuid, "diagnosis");

        var notebookConfig = genSandboxConfig(source);
        var path = storageService.uploadSandboxConfig(notebookConfig, config.configPrefix(), userUuid);

        submitSparkApp(tenant, userUuid, path, sourceId);
        log.infof("Sandbox diagnosis job submitted for user %s, source %d", userUuid, sourceId);
    }

    @Transactional
    NotebookConfig genSandboxConfig(com.procibernetica.blooquality.entity.internal.parameterization.Source source) {
        // Fetch ALL active diagnosis rules — sandbox applies all predefined rules automatically
        var rules = ruleRepository.find(
                "status = 'ACTIVE' AND type = ?1", RuleTypeEnum.DIAGNOSIS
        ).list();

        if (rules.isEmpty()) {
            throw ApiException.builder()
                    .code("SANDBOX_NO_RULES_AVAILABLE")
                    .message("No active diagnosis rules are available in the sandbox")
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }

        var ruleConfig = rules.stream().map(r -> NotebookConfig.RuleConfig.builder()
                .id(r.id)
                .expression(r.expression)
                .applicationType(r.getApplicationType())
                .type(r.type)
                .model(r.model != null && !r.model.isEmpty() ? r.model : "")
                .contextColumns(r.contextColumns != null ? r.contextColumns : new ArrayList<>())
                .targetColumn(r.targetColumn != null ? r.targetColumn : "")
                .build()
        ).toList();

        var fieldRuleIds = rules.stream().map(r -> r.id).toList();
        var sourceFieldConfigs = source.sourceFields.stream().map(sf ->
                NotebookConfig.FieldConfig.builder()
                        .name(sf.name)
                        .internalType(sf.internalType)
                        .rules(fieldRuleIds)
                        .importedRules(List.of())
                        .build()
        ).toList();

        var sourceRuleIds = rules.stream()
                .filter(r -> r.getApplicationType() == com.procibernetica.blooquality.entity.internal.rule.RuleApplicationType.SOURCE)
                .map(r -> r.id)
                .toList();

        return NotebookConfig.builder()
                .rules(ruleConfig)
                .imported(List.of())
                .sources(List.of(
                        NotebookConfig.SourceConfig.builder()
                                .id(source.id)
                                .sourceTable(sandboxConfig.schema() + "." + source.sourceTable)
                                .fields(sourceFieldConfigs)
                                .rules(sourceRuleIds)
                                .build()
                ))
                .build();
    }

    private void submitSparkApp(String tenant, String userUuid, String configPath, Long sourceId) {
        var sparkApp = new SparkApplication();
        var meta = new ObjectMeta();
        meta.setNamespace(config.namespace());
        meta.setName("sandbox-%s-%s".formatted(userUuid.substring(0, 8), UUID.randomUUID().toString().substring(0, 8)));
        meta.setLabels(new HashMap<>(Map.of(
                K8SLabels.BLOOQUALITY_JOB_TYPE, "diagnosis",
                K8SLabels.BLOO_TENANT, tenant,
                K8SLabels.BLOOQUALITY_SANDBOX_USER, userUuid,
                K8SLabels.BLOOQUALITY_SOURCE, sourceId.toString()
        )));
        sparkApp.setMetadata(meta);

        var spec = SparkApplicationSpec.builder()
                .image(config.diagnosis().imageGen())
                .arguments(
                        List.of("--path", configPath, "--tenant", tenant)
                )
                .driver(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .memory(config.memory())
                                .memoryOverhead(config.memoryOverhead())
                                .memoryLimit(config.memoryLimit())
                                .envVars(Map.of("CONFIG_SOURCE", "gcs",
                                        "PYTHONPATH", "/app",
                                        "ETCD_HOST", "etcd.blooinfra.svc",
                                        "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python",
                                        "API_HOST", "blooquality-api.bloo.svc",
                                        "JOB_NAME", "sandbox_diagnosis_%s_%d".formatted(userUuid.substring(0, 8), sourceId),
                                        "JOB_TYPE", "DIAGNOSIS",
                                        "DB_IAM_USER", config.dbIamUser()))
                                .build()
                )
                .executor(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .memory(config.memory())
                                .memoryOverhead(config.memoryOverhead())
                                .envVars(Map.of("PYTHONPATH", "/app",
                                        "DB_IAM_USER", config.dbIamUser()))
                                .build()
                )
                .build();

        if (config.useYunikorn()) {
            spec.batchScheduler = "yunikorn";
            spec.batchSchedulerOptions = Map.of("queue", config.yunikornQueue());
        }

        sparkApp.setSpec(spec);
        k8s.resource(sparkApp).inNamespace(config.namespace()).createOr(NonDeletingOperation::update);
    }

    private void checkNoRunningJob(String userUuid, String jobType) {
        var existing = k8s.resources(SparkApplication.class)
                .inNamespace(config.namespace())
                .withLabel(K8SLabels.BLOOQUALITY_SANDBOX_USER, userUuid)
                .withLabel(K8SLabels.BLOOQUALITY_JOB_TYPE, jobType)
                .list(10, null)
                .getItems();

        boolean hasRunning = existing.stream().anyMatch(s -> {
            var state = s.getStatus();
            if (state == null) return true;
            return state.applicationState.state == SparkApplicationStatus.ApplicationStateType.RUNNING ||
                    state.applicationState.state == SparkApplicationStatus.ApplicationStateType.SUBMITTED;
        });

        if (hasRunning) {
            throw new ApiException("JOB_ALREADY_RUNNING", "A " + jobType + " job is already running", Response.Status.CONFLICT);
        }
    }
}

