package com.procibernetica.blooquality.service.process;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.dto.notebooks.NotebookConfig;
import com.procibernetica.blooquality.dto.request.process.JobRequest;
import com.procibernetica.blooquality.dto.views.externalrule.GenConfigRequest;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.k8s.SparkApplicationSpec;
import com.procibernetica.blooquality.repository.internal.rules.ExternalRuleRepository;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.restclient.RuleMakerResource;
import com.procibernetica.blooquality.service.TableService;
import com.procibernetica.blooquality.service.gcp.StorageService;
import com.procibernetica.blooquality.service.internal.parameterization.SourceService;
import io.fabric8.kubernetes.api.model.ObjectMeta;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.rest.client.inject.RestClient;

import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

@ApplicationScoped
@JBossLog
public class DiagRemService {

    @Inject
    private SecurityIdentity identity;

    @Inject
    private JobService jobService;

    @Inject
    private RuleRepository ruleRepository;

    @Inject
    private ExternalRuleRepository externalRuleRepository;

    @Inject
    private SourceService sourceService;

    @Inject
    private StorageService storageService;

    @Inject
    private TableService tableService;

    @Inject
    private JobsConfig config;

    @Inject
    @RestClient
    private RuleMakerResource ruleMakerResource;

    @Inject
    private TokenBalanceService tokenBalanceService;


    public void runJob(JobType type, JobRequest request){
        // Token balance gate – throws HTTP 402 if the tenant cannot afford this job
        this.tokenBalanceService.checkBalance(type);

        // Generate config first to get rule count (remediation scales by rules × rows, not just rows)
        var notebookConfig = this.genJobConfig(type, request);
        int totalRules = notebookConfig.rules.size() + notebookConfig.imported.size();

        // Estimate row count from the catalog (instant — no table scan) to choose the executor count
        var source = this.sourceService.getSource(request.sourceId);
        long rowCount = this.tableService.estimateTableRowCount(source.sourceTable);
        int executors = this.resolveExecutorCount(type, rowCount, totalRules);
        log.infof("Source '%s' (%d rules, %d rows) → allocating %d executor(s)",
                  source.sourceTable, totalRules, rowCount, executors);

        var path = this.storageService.uploadConfig(notebookConfig, this.config.configPrefix());
        this.submitSparkApp(type, path, Map.of(K8SLabels.BLOOQUALITY_SOURCE, request.sourceId.toString()), executors);
    }

    /**
     * Resolve the number of Spark executor pods based on job type, row count, and rule count.
     * Remediation jobs have broadcast memory pressure proportional to rule count, so they need
     * more executors even for small tables when rule count is high.
     */
    private int resolveExecutorCount(JobType type, long rowCount, int ruleCount) {
        var scaling = this.config.scaling();

        // For remediation, check rule count first (broadcast memory pressure)
        if (type == JobType.REMEDIATION && ruleCount >= 20) {
            // Many rules → force at least MEDIUM executors to distribute broadcast memory
            if (rowCount >= scaling.largeThreshold())  return scaling.largeExecutors();
            return Math.max(scaling.mediumExecutors(), 2); // At least 2 executors for high rule count
        }

        // Standard row-based scaling for diagnosis or low-rule remediation
        if (rowCount >= scaling.largeThreshold())  return scaling.largeExecutors();
        if (rowCount >= scaling.mediumThreshold()) return scaling.mediumExecutors();
        return scaling.smallExecutors();
    }

    /**
     * Generate the spark notebook config
     * @param type The job type (REM; DIAG)
     * @param request the job request that contains the source
     * @return a Notebook config ready to be used by a spark notebook
     * @implNote  The original impl supported multiple sources, implementing that shouldn't be that difficult.
     * The impl right now is not the most optimized thing in the world but is good enough for now at least
     */
    @Transactional
    public NotebookConfig genJobConfig(JobType type, JobRequest request) {
        var source = this.sourceService.getSource(request.sourceId);
        var rules = this.ruleRepository.getRulesForConfig(type == JobType.DIAGNOSIS ? RuleTypeEnum.DIAGNOSIS : RuleTypeEnum.REMEDIATION, request.sourceId);
        var imported = this.externalRuleRepository.getImportedRules(request.sourceId);
        if(rules.isEmpty() && imported.isEmpty()){
            throw ApiException.builder()
                    .code("JOB_BAD_CONFIG_NO_RULES")
                    .message("Source exists but no rules are associated with it")
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }


        var ruleConfig = rules.parallelStream().map(r -> NotebookConfig.RuleConfig.builder()
                .id(r.id)
                .expression(r.expression)
                .applicationType(r.getApplicationType())
                .type(r.type)
                .model(r.model != null && !r.model.isEmpty() ? r.model : "")
                .contextColumns(r.contextColumns != null ? r.contextColumns : new ArrayList<>())
                .diagnosisRuleId(r.diagnosisRuleId != null ? r.diagnosisRuleId : null) // This is just for remediation rules, if it's a diagnosis rule this will be null and that's fine
                .targetColumn(r.targetColumn != null ? r.targetColumn : "")
                .build()
        ).toList();

        var sourceFieldConfig = new HashMap<Long, NotebookConfig.FieldConfig>();

        // TODO optimize this, the batch fetching helps but this is definitively not the best option, a query projection (like the original impl)
        // is a better approach, also this brings all fields despite they having or not associated rules, thats not completly bad but maybe is important
        // to not bring those
        source.sourceFields.forEach(s -> {
                sourceFieldConfig.computeIfAbsent(s.id, isf ->
                        NotebookConfig.FieldConfig.builder()
                                .internalType(s.internalType)
                                .name(s.name)
                                .rules(Stream.concat(s.rules.stream().map(r -> r.id), Stream.concat(s.pythonFunRule.stream().map(r -> r.id), Stream.concat(s.aiFunRule.stream().map(r -> r.id), s.aiEnrichRule.stream().map(r -> r.id)))).toList())
                                .importedRules(new LinkedList<>())
                                .build()
                );
            }
        );

        List<NotebookConfig.ImportedRuleConfig> importedConfig = List.of();

        if(!imported.isEmpty()){
            var r = new GenConfigRequest(imported.stream().map(s -> s.externalRule).toList());
            var res = this.ruleMakerResource.getConfigRules(r);
            // The original idea was to pass spark the rules in a separate way (diagnosis, remediation)
            // But that's somehow slow at api level (in responsiveness time (3 - 5 seconds) the client wants the response quickly)
            // And if we add more rule types/process that becomes kinda messy, let spark handle that

            importedConfig = Stream.concat(
                    res.d_rules.stream().map(s-> NotebookConfig.ImportedRuleConfig.builder()
                            .type(RuleTypeEnum.DIAGNOSIS)
                            .expression(s.expression())
                            .id(s.id())
                            .build()
                    ),
                    res.r_rules.stream().map(s -> NotebookConfig.ImportedRuleConfig.builder()
                            .type(RuleTypeEnum.REMEDIATION)
                            .expression(s.expression())
                            .id(s.id())
                            .build()
                    )
            ).toList();


            imported.parallelStream().collect(Collectors.groupingBy(s -> s.sf.id)).forEach((key, values) -> {
                var first = values.getFirst().sf; // this shouldn't throw ever
                var sf = sourceFieldConfig.computeIfAbsent(key, f ->
                    NotebookConfig.FieldConfig.builder()
                            .internalType(first.internalType)
                            .name(first.name)
                            .rules(new LinkedList<>())
                            .importedRules(new LinkedList<>())
                            .build()
                 );
                sf.importedRules().addAll(values.parallelStream().map(s -> s.externalRule).toList());
            });

        }

        return NotebookConfig.builder()
                .rules(ruleConfig)
                .imported(importedConfig)
                .sources(
                        // Only one source supported atm
                        List.of(
                                NotebookConfig.SourceConfig.builder()
                                        .id(source.id)
                                        .sourceTable(source.sourceTable)
                                        .fields(sourceFieldConfig.values().stream().toList())
                                        .rules(source.rules != null ? source.rules.stream().map(r -> r.id).toList() : new ArrayList<>())
                                        .build()
                        )
                )
                .build();
    }

    /**
     * Submit the sparkjob
     * @param type Jobtype REM or DIAG, should not pass profiling here due to the difference in config
     * @param path path to the spark job json config
     * @param extraLabels extra k8s labels to attach to the sparkjob resource, can be null
     * @param executors number of executor pods to allocate (determined by row-count scaling)
     */
    private void submitSparkApp(JobType type, String path, Map<String, String> extraLabels, int executors) {
        String tenant  = this.identity.getAttribute("org");
        String jobName = "blooquality-%s-%s".formatted(tenant, UUID.randomUUID());
        String jobType = type == JobType.REMEDIATION ? "REMEDIATION" : "DIAGNOSIS";

        var sparkApp = new SparkApplication();
        var meta = new ObjectMeta();
        var labels = new HashMap<>(Map.of(K8SLabels.BLOOQUALITY_JOB_TYPE, type == JobType.REMEDIATION ? "remediation" : "diagnosis"));
        if(extraLabels != null){
            labels.putAll(extraLabels);
        }
        meta.setNamespace(this.config.namespace());
        meta.setName(jobName);
        meta.setLabels(labels);

        sparkApp.setMetadata(meta);

        // Use higher memory for remediation (broadcast memory pressure from many rules)
        boolean isRemediation = type == JobType.REMEDIATION;

        // Spark memory tuning for remediation jobs with many broadcast variables
        Map<String, String> sparkConf = new HashMap<>();
        if (isRemediation) {
            sparkConf.put("spark.memory.fraction", "0.75");           // Increase execution/storage memory (default 0.6)
            sparkConf.put("spark.memory.storageFraction", "0.3");     // Favor execution over storage (default 0.5)
            sparkConf.put("spark.sql.autoBroadcastJoinThreshold", "-1"); // Disable auto-broadcast joins
            sparkConf.put("spark.default.parallelism", String.valueOf(executors * 2)); // More tasks to avoid stragglers
        }

        var spec = SparkApplicationSpec.builder()
                .image(type == JobType.REMEDIATION ? this.config.remediation().imageGen() : this.config.diagnosis().imageGen())
                .arguments(
                        List.of("--path", path, "--tenant", tenant)
                )
                .sparkConf(sparkConf.isEmpty() ? null : sparkConf)
                .driver(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .memory(this.config.memory())
                                .memoryOverhead(this.config.memoryOverhead())
                                .memoryLimit(this.config.memoryLimit())
                                .envVars(Map.of(
                                        "CONFIG_SOURCE", "gcs",
                                        "PYTHONPATH", "/app",
                                        "ETCD_HOST", "etcd.blooinfra.svc",
                                        "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python",
                                        "DB_IAM_USER", this.config.dbIamUser(),
                                        "OUTPUT_BUCKET", this.config.outputBucket(),
                                        "DIAGNOSIS_FAILED_RECORDS_BUCKET", this.config.diagnosisFailedRecordsBucket(),
                                        // Callback env vars — used by the Spark job to POST /internal/jobs/complete
                                        "API_HOST", "blooquality-api.bloo.svc",
                                        "JOB_NAME", jobName,
                                        "JOB_TYPE", jobType))
                                .build()
                )
                .executor(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .instances(executors)
                                .memory(this.config.memory())
                                .memoryOverhead(this.config.memoryOverhead())
                                .envVars(Map.of("PYTHONPATH", "/app",
                                        "DB_IAM_USER", this.config.dbIamUser()))
                                .build()
                )
                .build();

        if (this.config.useYunikorn()) {
            spec.batchScheduler = "yunikorn";
            spec.batchSchedulerOptions = Map.of("queue", this.config.yunikornQueue());
        }

        sparkApp.setSpec(spec);
        this.jobService.submitJob(sparkApp);
    }
}
