package com.procibernetica.blooquality.sandbox.controller;

import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import com.procibernetica.blooquality.sandbox.dto.request.SandboxJobRequest;
import com.procibernetica.blooquality.sandbox.dto.request.SandboxRegisterRequest;
import com.procibernetica.blooquality.sandbox.dto.response.*;
import com.procibernetica.blooquality.dto.response.process.JobStatusResponse;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.entity.internal.rule.RuleStatus;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import com.procibernetica.blooquality.metrics.BlooCount;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.sandbox.entity.SandboxUser;
import com.procibernetica.blooquality.sandbox.repository.SandboxUserRepository;
import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import com.procibernetica.blooquality.sandbox.security.SandboxJwtService;
import com.procibernetica.blooquality.sandbox.service.SandboxCsvService;
import com.procibernetica.blooquality.sandbox.service.SandboxSourceService;
import com.procibernetica.blooquality.sandbox.service.process.SandboxAutodiagnosisService;
import com.procibernetica.blooquality.sandbox.service.process.SandboxDiagnosisService;
import com.procibernetica.blooquality.sandbox.service.process.SandboxJobStatusService;
import com.procibernetica.blooquality.sandbox.service.process.SandboxProfilingService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.PermitAll;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import org.jboss.resteasy.reactive.RestResponse;
import org.jboss.resteasy.reactive.multipart.FileUpload;

import java.io.FileInputStream;
import java.io.IOException;
import java.util.List;
import java.util.Map;

/**
 * Sandbox controller for unauthenticated users.
 * <p>
 * - POST /sandbox/register: registers a new sandbox user and returns a JWT token.
 * - All other endpoints require the X-Sandbox-Token header containing a valid JWT.
 * <p>
 * Users can:
 * - Register with an email to get a JWT token
 * - Upload 1 CSV file (creates a table in sandbox DB)
 * - Run profiling on uploaded data
 * - Run diagnosis with predefined rules
 * - List their tables and job statuses
 * - Delete their data
 */
@Path("/sandbox")
@PermitAll
@RunOnVirtualThread
@Produces(MediaType.APPLICATION_JSON)
public class SandboxController {

    @Inject
    SandboxCsvService sandboxCsvService;

    @Inject
    SandboxSourceService sandboxSourceService;

    @Inject
    SandboxProfilingService sandboxProfilingService;

    @Inject
    SandboxDiagnosisService sandboxDiagnosisService;

    @Inject
    SandboxAutodiagnosisService sandboxAutodiagnosisService;

    @Inject
    SandboxJobStatusService sandboxJobStatusService;

    @Inject
    RuleRepository ruleRepository;

    @Inject
    SandboxContext sandboxContext;

    @Inject
    SandboxConfig sandboxConfig;

    @Inject
    SandboxJwtService jwtService;

    @Inject
    SandboxUserRepository sandboxUserRepository;

    // ===== Registration =====

    /**
     * Register a new sandbox user. Generates a UUID, persists it with the given email,
     * and returns a signed JWT token valid for 2-3 hours.
     * This endpoint does NOT require a token.
     */
    @POST
    @Path("/register")
    @Consumes(MediaType.APPLICATION_JSON)
    @Transactional
    public SandboxRegisterResponse register(@Valid SandboxRegisterRequest request) {
        var user = SandboxUser.builder()
                .email(request.email)
                .build();
        sandboxUserRepository.persistAndFlush(user);

        String token = jwtService.generateToken(user.userId, user.email);
        return SandboxRegisterResponse.builder()
                .token(token)
                .build();
    }

    // ===== CSV Upload =====

    /**
     * Upload a CSV file (max 3MB, limit 1 per user). Creates a table in the sandbox database
     * and returns the source entity information so the frontend can use the sourceId for profiling/diagnosis.
     */
    @POST
    @Path("/upload")
    @Consumes(MediaType.MULTIPART_FORM_DATA)
    public SandboxUploadResponse uploadCsv(@FormParam("file") FileUpload file) throws IOException {
        String userUuid = sandboxContext.getUserUuid();

        if (file == null || file.filePath() == null) {
            throw new BadRequestException("CSV file is required");
        }

        long fileSize = file.size();
        String fileName = file.fileName() != null ? file.fileName() : "upload.csv";

        try (var inputStream = new FileInputStream(file.filePath().toFile())) {
            var result = sandboxCsvService.uploadCsv(inputStream, fileName, userUuid, fileSize);

            var source = sandboxSourceService.createSandboxSource(result.tableName(), userUuid);

            return SandboxUploadResponse.builder()
                    .tableName(result.tableName())
                    .columns(result.columns())
                    .rowCount(result.rowCount())
                    .sourceId(source.id)
                    .build();
        }
    }

    // ===== Tables =====

    /**
     * List all tables owned by this sandbox user
     */
    @GET
    @Path("/tables")
    public List<SandboxTableResponse> getUserTables() {
        String userUuid = sandboxContext.getUserUuid();
        var tableNames = sandboxCsvService.getUserTables(userUuid);
        return tableNames.stream().map(name -> {
            var columns = sandboxCsvService.getTableColumns(name);
            return SandboxTableResponse.builder()
                    .tableName(name)
                    .columns(columns.stream().map(SandboxCsvService.ColumnInfo::name).toList())
                    .build();
        }).toList();
    }

    // ===== Rules =====

    /**
     * Get all predefined diagnosis rules that will be automatically applied during diagnosis.
     * These rules are applied to all sandbox users — no selection needed.
     */
    @GET
    @Path("/rules")
    public List<SandboxRuleResponse> getAvailableRules() {
        var rules = ruleRepository.find(
                "status = ?1 AND type = ?2",
                RuleStatus.ACTIVE,
                RuleTypeEnum.DIAGNOSIS
        ).list();

        return rules.stream().map(r -> SandboxRuleResponse.builder()
                .id(r.id)
                .name(r.name)
                .description(r.description)
                .expression(r.expression)
                .dimension(r.dimension)
                .type(r.type)
                .applicationType(r.getApplicationType())
                .build()
        ).toList();
    }

    // ===== Jobs =====

    /**
     * Get job statuses for this sandbox user
     */
    @GET
    @Path("/jobs")
    public List<JobStatusResponse> getJobs(@NotNull @QueryParam("jobType") JobType type) {
        return sandboxJobStatusService.getJobStatuses(type);
    }

    // ===== Profiling Results =====

    /**
     * Get profiling results for this sandbox user's uploaded data.
     * Returns an array of chart objects, each with chartName, chartType, and data.
     * The frontend uses this to render profiling dashboard charts.
     * <p>
     * Charts returned:
     * <ol>
     *   <li>Calidad general de datos (gauge) — average column quality score</li>
     *   <li>Total de registros (numeric) — total data count</li>
     *   <li>Valores únicos (numeric) — sum of distinct values</li>
     *   <li>Total columnas (numeric) — total column count</li>
     *   <li>Total filas (numeric) — total row count</li>
     *   <li>Top 10 nulos por campo (bar) — top 10 columns by null count</li>
     *   <li>Total Nulos (numeric) — total null count across all columns</li>
     *   <li>Promedio de datos DAMA (spider) — average DAMA dimension scores</li>
     *   <li>Tipo de datos (pie) — data type distribution</li>
     *   <li>Tabla resumen (table) — per-column summary with scores</li>
     * </ol>
     */
    @GET
    @Path("/profiling/results")
    public List<ProfilingChartResponse> getProfilingResults() {
        return sandboxProfilingService.getProfilingResults();
    }

    /**
     * Get autodiagnosis results for this sandbox user.
     * Returns an empty array if the autodiagnosis has not yet finished.
     * <p>
     * Charts returned (when ready):
     * <ol>
     *   <li>Fallas en las distribucion (pie)</li>
     *   <li>Porcentaje promedio de fallas (numeric)</li>
     *   <li>Total de reglas aplicadas (numeric)</li>
     *   <li>Porcentaje de fallos por columnas (bar)</li>
     *   <li>Detalles autodiagnostico (table)</li>
     * </ol>
     */
    @GET
    @Path("/autodiagnosis/results")
    public List<ProfilingChartResponse> getAutodiagnosisResults() {
        return sandboxAutodiagnosisService.getAutodiagnosisResults();
    }

    /**
     * Get diagnosis results for this sandbox user's most recent diagnosis run.
     * Returns an array of chart objects ready for the frontend dashboard.
     * Uses data from {@code bq_results.d_control} and {@code bq_results.diagnosis} tables.
     * <p>
     * Resumen ejecutivo:
     * <ol>
     *   <li>Top 10 hallazgos por fuente (pie) — findings grouped by source</li>
     *   <li>Reglas con hallazgos (numeric) — distinct rules with findings &gt; 0</li>
     *   <li>Reglas ejecutadas (numeric) — distinct rules executed</li>
     *   <li>Conformidad (numeric) — SUM(passed_count) / SUM(row_count) as %</li>
     *   <li>Cantidad de Hallazgos (numeric) — total non-conformant count</li>
     *   <li>Registros evaluados (numeric) — total rows evaluated</li>
     *   <li>Resultados diagnóstico (table) — per-row detail with severity</li>
     * </ol>
     * Análisis de campos:
     * <ol start="8">
     *   <li>Porcentaje de hallazgos por dimensión a lo largo del tiempo (linear)</li>
     *   <li>Detalle de registros por fecha de análisis (bar)</li>
     *   <li>Concentración de hallazgos por regla (bar)</li>
     *   <li>Cantidad de hallazgos por campo (bar)</li>
     *   <li>Porcentaje de hallazgos por dimensión (pie)</li>
     *   <li>Concentración de hallazgos por dimensión y campo (bar — stacked)</li>
     * </ol>
     */
    @GET
    @Path("/diagnosis/results")
    public List<ProfilingChartResponse> getDiagnosisResults() {
        return sandboxDiagnosisService.getDiagnosisResults();
    }

    /**
     * Run profiling on a sandbox source
     */
    @POST
    @Path("/profiling")
    @Consumes(MediaType.APPLICATION_JSON)
    @BlooCount(name = "bloo_blooquality_process_started", tags = {"jobType", "sandbox_profiling"})
    public RestResponse<Map<String, String>> runProfiling(@Valid SandboxJobRequest request) {
        sandboxProfilingService.runProfiling(request.sourceId);
        return RestResponse.accepted(Map.of("status", "queued"));
    }

    /**
     * Run diagnosis on a sandbox source using all predefined active diagnosis rules.
     * Rules are applied automatically — the user does not select them.
     */
    @POST
    @Path("/diagnosis")
    @Consumes(MediaType.APPLICATION_JSON)
    @BlooCount(name = "bloo_blooquality_process_started", tags = {"jobType", "sandbox_diagnosis"})
    public RestResponse<Map<String, String>> runDiagnosis(@Valid SandboxJobRequest request) {
        sandboxDiagnosisService.runDiagnosis(request.sourceId);
        return RestResponse.accepted(Map.of("status", "queued"));
    }

    // ===== Data Deletion =====

    /**
     * Delete ALL data for this sandbox user (tables + source entities).
     */
    @DELETE
    @Path("/data")
    public RestResponse<Map<String, Object>> deleteAllData() {
        String userUuid = sandboxContext.getUserUuid();
        sandboxSourceService.deleteUserSources(userUuid);
        int tablesDeleted = sandboxCsvService.deleteUserData(userUuid);
        return RestResponse.ok(Map.of(
                "status", "deleted",
                "tablesDeleted", tablesDeleted
        ));
    }
}

