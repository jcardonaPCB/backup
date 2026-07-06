package com.procibernetica.blooquality.sandbox.service.process;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.k8s.SparkApplicationSpec;
import com.procibernetica.blooquality.k8s.SparkApplicationStatus;
import com.procibernetica.blooquality.sandbox.dto.response.ChartType;
import com.procibernetica.blooquality.sandbox.dto.response.ProfilingChartResponse;
import com.procibernetica.blooquality.sandbox.entity.ProfilingControl;
import com.procibernetica.blooquality.sandbox.entity.ProfilingResult;
import com.procibernetica.blooquality.sandbox.repository.ProfilingControlRepository;
import com.procibernetica.blooquality.sandbox.repository.ProfilingResultRepository;
import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import com.procibernetica.blooquality.sandbox.service.SandboxSourceService;
import io.fabric8.kubernetes.api.model.ObjectMeta;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.dsl.NonDeletingOperation;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;

import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Sandbox-specific profiling service. Uses SandboxContext instead of SecurityIdentity.
 */
@ApplicationScoped
@JBossLog
public class SandboxProfilingService {

    @Inject
    SandboxContext sandboxContext;

    @Inject
    SandboxSourceService sandboxSourceService;

    @Inject
    JobsConfig config;

    @Inject
    SandboxConfig sandboxConfig;

    @Inject
    KubernetesClient k8s;

    @Inject
    ProfilingControlRepository profilingControlRepository;

    @Inject
    ProfilingResultRepository profilingResultRepository;


    // ===== Profiling results endpoint logic =====

    /**
     * Fetch profiling results for the current sandbox user and build chart data.
     * <p>
     * Flow:
     * 1. Get user UUID from SandboxContext
     * 2. Query {@code bq_results.p_control} via {@link ProfilingControlRepository}
     *    to find the most recent run (matched via table_name containing the UUID)
     * 3. Query {@code bq_results.profiling_results} via {@link ProfilingResultRepository}
     *    for all rows with that run_id
     * 4. Compute all 10 charts from the entity data and return them
     *
     * @return list of chart objects ready for frontend consumption
     */
    public List<ProfilingChartResponse> getProfilingResults() {
        String userUuid = sandboxContext.getUserUuid();
        String uuidPart = userUuid.replace("-", "");

        // Step 1: Find the most recent p_control row for this user
        ProfilingControl control = profilingControlRepository
                .find("tableName LIKE ?1", Sort.descending("profilingDate"), "%_" + uuidPart)
                .firstResult();

        if (control == null) {
            return List.of();
        }

        // Step 2: Fetch all profiling result rows for that run_id
        List<ProfilingResult> results = profilingResultRepository
                .find("runId = ?1", control.runId)
                .list();

        if (results.isEmpty()) {
            return List.of();
        }

        // Step 3: Build profiling charts only
        return buildCharts(control, results);
    }

    // ===== Chart builders =====

    private List<ProfilingChartResponse> buildCharts(ProfilingControl control, List<ProfilingResult> results) {
        var charts = new ArrayList<ProfilingChartResponse>();

        // 1. Calidad general de datos — AVG(column_score) — gauge chart (0–100%)
//        double avgColumnScore = results.stream()
//                .mapToDouble(ProfilingResult::getColumnScore)
//                .average()
//                .orElse(0.0);
        double avgColumnScore = control.generalQuality != null ? control.generalQuality * 100 : avgOfNonNull(results, ProfilingResult::getColumnScore);
        charts.add(ProfilingChartResponse.builder()
                .chartName("Calidad general de datos")
                .chartType(ChartType.GAUGE)
                .data(Map.of("value", round(avgColumnScore)))
                .build());

        // 2. Total de registros — SUM(DISTINCT data_count)
        charts.add(ProfilingChartResponse.builder()
                .chartName("Cant. Valores analizados")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", control.dataCount))
                .build());

        // 3. Valores únicos — SUM(distinct_count)
        long totalDistinct = results.stream().mapToLong(r -> r.distinctCount).sum();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Valores únicos")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", totalDistinct))
                .build());

        // 4. Total columnas — SUM(DISTINCT column_count)
        charts.add(ProfilingChartResponse.builder()
                .chartName("Total columnas")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", control.columnCount))
                .build());

        // 5. Total filas — SUM(DISTINCT row_count)
        charts.add(ProfilingChartResponse.builder()
                .chartName("Total filas")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", control.rowCount))
                .build());

        // 6. Top 10 nulos por campo — column_name + SUM(null_count), GROUP BY, ORDER BY DESC, LIMIT 10
        var top10Nulls = results.stream()
                .collect(Collectors.groupingBy(r -> r.columnName, Collectors.summingLong(r -> r.nullCount)))
                .entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .limit(10)
                .map(e -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("column_name", e.getKey());
                    m.put("null_count", e.getValue());
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Top 10 nulos por campo")
                .chartType(ChartType.BAR)
                .data(top10Nulls)
                .build());

        // 7. Total Nulos — SUM(null_count)
        long totalNulls = results.stream().mapToLong(r -> r.nullCount).sum();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Total Nulos")
                .chartType(ChartType.NUMERIC)
                .data(Map.of("value", totalNulls))
                .build());

        // 8. Promedio de datos DAMA — AVG of each DAMA dimension — spider/radar chart
        var damaData = new LinkedHashMap<String, Object>();
        damaData.put("unicidad", Map.of("value", round(avgOfNonNull(results, r -> r.damaUniqueness)), "description", "Grado en que cada registro existe una sola vez. Datos duplicados indican que el mismo hecho fue registrado más de una vez."));
        damaData.put("validez", Map.of("value", round(avgOfNonNull(results, r -> r.damaValidity)), "description", "Grado en que los valores conforman al dominio esperado para su tipo: formato correcto, dentro del rango de valores posibles, sin representaciones degeneradas."));
        damaData.put("sensatez", Map.of("value", round(avgOfNonNull(results, r -> r.damaReasonability)), "description", "Grado en que la distribución de valores sigue un patrón estadísticamente plausible. Valores que se alejan extremadamente del resto son señal de error en el origen."));
        damaData.put("completitud", Map.of("value", round(avgOfNonNull(results, r -> r.damaCompleteness)), "description", "Grado en que los datos están presentes y no ausentes. Un dato incompleto es un dato que debería existir pero no existe."));
        damaData.put("consistencia", Map.of("value", round(avgOfNonNull(results, r -> r.damaConsistency)), "description", "Grado en que los datos no se contradicen entre sí dentro del mismo dataset o entre datasets relacionados. Dos columnas que deberían coincidir deben hacerlo siempre."));
        charts.add(ProfilingChartResponse.builder()
                .chartName("Promedio de datos DAMA")
                .chartType(ChartType.SPIDER)
                .data(damaData)
                .build());

        // 9. Tipo de datos — data_type + COUNT(*) grouped by data_type
        var dataTypes = results.stream()
                .collect(Collectors.groupingBy(r -> r.dataType, Collectors.counting()))
                .entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .map(e -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("data_type", e.getKey());
                    m.put("count", e.getValue());
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Tipo de formato por columna")
                .chartType(ChartType.PIE)
                .data(dataTypes)
                .build());

        // 10. Tabla resumen — column_name, data_type, null_count, distinct_count, column_score
        var summaryTable = results.stream()
                .map(r -> {
                    var m = new LinkedHashMap<String, Object>();
                    m.put("column_name", r.columnName);
                    m.put("data_type", r.dataType);
                    m.put("null_count", r.nullCount);
                    m.put("distinct_count", r.distinctCount);
                    m.put("column_score", round(r.getColumnScore()));
                    return (Map<String, Object>) m;
                })
                .toList();
        charts.add(ProfilingChartResponse.builder()
                .chartName("Tabla resumen")
                .chartType(ChartType.TABLE)
                .data(summaryTable)
                .build());

        return charts;
    }

    // ===== Utility methods =====

    /**
     * Compute AVG of a nullable Double field, ignoring nulls (matching SQL AVG behavior).
     */
    private double avgOfNonNull(List<ProfilingResult> results, Function<ProfilingResult, Double> getter) {
        return results.stream()
                .map(getter)
                .filter(Objects::nonNull)
                .mapToDouble(Double::doubleValue)
                .average()
                .orElse(0.0);
    }

    private static double round(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    // ===== Job submission =====

    public void runProfiling(Long sourceId) {
        String userUuid = sandboxContext.getUserUuid();
        String tenant = sandboxContext.getTenantId();
        var source = sandboxSourceService.getSandboxSource(sourceId, userUuid);

        checkNoRunningJob(userUuid, "profiling");

        var sparkApp = new SparkApplication();
        var meta = new ObjectMeta();
        meta.setNamespace(config.namespace());
        meta.setName("sandbox-%s-%s".formatted(userUuid.substring(0, 8), UUID.randomUUID().toString().substring(0, 8)));
        meta.setLabels(new HashMap<>(Map.of(
                K8SLabels.BLOOQUALITY_JOB_TYPE, "profiling",
                K8SLabels.BLOO_TENANT, tenant,
                K8SLabels.BLOOQUALITY_SANDBOX_USER, userUuid
        )));
        sparkApp.setMetadata(meta);

        var spec = SparkApplicationSpec.builder()
                .image(config.profiling().imageGen())
                .sparkVersion("3.5.0")
                .arguments(
                        List.of("--source_table", sandboxConfig.schema() + "." + source.sourceTable,
                                "--tenant", tenant,
                                "--target_schema", "bq_results",
                                "--source_id", sourceId.toString(),
                                "--sample_fraction", String.valueOf(0.1))
                )
                .driver(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .envVars(Map.of(
//                                        "SPARK_VERSION", "3.5",
                                        "PYTHONPATH", "/app",
//                                        "ETCD_HOST", "etcd.blooinfra.svc",
                                        "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python",
//                                        "LLM_SERVER_URL", "http://gemma4-e2b-service.ml.svc.cluster.local",
//                                        "LLM_CTX_SIZE", "32768",
//                                        "LLM_MAX_TOKENS", "8192",
//                                        "LLM_THREADS", "4",
//                                        "URL_CHAT_COMPLETIONS", "/api/chat",
                                        "API_HOST", "blooquality-api.bloo.svc",
                                        "JOB_NAME", "sandbox_profiling_%s_%d".formatted(userUuid.substring(0, 8), sourceId),
                                        "JOB_TYPE", "PROFILING",
                                        "BLOOQUALITY_ENV", "sandbox",
                                        "DB_IAM_USER", config.dbIamUser()))
                                .build()
                )
                .executor(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .envVars(Map.of("PYTHONPATH", "/app", "SPARK_VERSION", "3.5",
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
        log.infof("Sandbox profiling job submitted for user %s, source %d", userUuid, sourceId);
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
