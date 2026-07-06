package com.procibernetica.blooquality.service.process;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.dto.request.process.JobRequest;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.k8s.SparkApplicationSpec;
import com.procibernetica.blooquality.service.TableService;
import com.procibernetica.blooquality.service.internal.parameterization.SourceService;
import io.fabric8.kubernetes.api.model.ObjectMeta;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;

import java.util.List;
import java.util.Map;
import java.util.UUID;

@ApplicationScoped
public class ProfilingService {
    @Inject
    SecurityIdentity identity;

    @Inject
    JobService jobService;

    @Inject
    JobsConfig config;

    @Inject
    SourceService sourceService;

    @Inject
    TableService tableService;

    @Inject
    TokenBalanceService tokenBalanceService;


    public void runProfiling(JobRequest request){
        String tenant  = this.identity.getAttribute("org");

        // Token balance gate – throws HTTP 402 if the tenant cannot afford this job
        this.tokenBalanceService.checkBalance(JobType.PROFILING);

        // Estimate row count from the catalog (instant — no table scan) to choose the executor count
        var source = this.sourceService.getSource(request.sourceId);
        long rowCount = this.tableService.estimateTableRowCount(source.sourceTable);
        var scaling = this.config.scaling();
        int executors;
        if (rowCount >= scaling.largeThreshold())       executors = scaling.largeExecutors();
        else if (rowCount >= scaling.mediumThreshold()) executors = scaling.mediumExecutors();
        else                                            executors = scaling.smallExecutors();

        String jobName = "blooquality-%s-%s".formatted(tenant, UUID.randomUUID());
        var sparkApp = new SparkApplication();
        var meta = new ObjectMeta();
        meta.setNamespace(this.config.namespace());
        meta.setName(jobName);
        meta.setLabels(
                Map.of(K8SLabels.BLOOQUALITY_JOB_TYPE, "profiling",
                        K8SLabels.BLOO_TENANT, tenant)
        );
        sparkApp.setMetadata(meta);

        var spec = SparkApplicationSpec.builder()
                .image(this.config.profiling().imageGen())
                .sparkVersion("3.5.0") // Per pydeequ requeriments
                .arguments(
                        List.of("--source_table", "tenant_data." + source.sourceTable, "--tenant", tenant, "--target_schema", "bq_results")
                )
                .driver(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .envVars(Map.of(
                                        "CONFIG_SOURCE", "gcs",
                                        "SPARK_VERSION", "3.5",
                                        "PYTHONPATH", "/app",
                                        "ETCD_HOST", "etcd.blooinfra.svc",
                                        "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python",
                                        "DB_IAM_USER", this.config.dbIamUser(),
                                        // Callback env vars — used by the Spark job to POST /internal/jobs/complete
                                        "API_HOST", "blooquality-api.bloo.svc",
                                        "JOB_NAME", jobName,
                                        "JOB_TYPE", "PROFILING"))
                                .build()
                )
                .executor(
                        SparkApplicationSpec.SparkPodSpec.builder()
                                .instances(executors)
                                .envVars(Map.of("PYTHONPATH", "/app", "SPARK_VERSION", "3.5",
                                        "DB_IAM_USER", this.config.dbIamUser()))
                                .build()
                )
                .build();

        if(this.config.useYunikorn()){
            spec.batchScheduler = "yunikorn";
            spec.batchSchedulerOptions = Map.of("queue", this.config.yunikornQueue());
        }

        sparkApp.setSpec(spec);
        this.jobService.submitJob(sparkApp);
    }
}
