package com.procibernetica.blooquality.service.process;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.dto.response.process.JobStatusResponse;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.k8s.SparkApplicationStatus;
import io.fabric8.kubernetes.api.model.ObjectMeta;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.dsl.NonDeletingOperation;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.quarkus.security.identity.SecurityIdentity;
import io.smallrye.common.constraint.NotNull;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;

import java.util.*;

@JBossLog
@ApplicationScoped
public class JobService {
    @Inject
    KubernetesClient k8s;

    @Inject
    JobsConfig config;

    @Inject
    SecurityIdentity identity;

    @Inject
    MeterRegistry registry;

    protected void submitJob(SparkApplication sparkApp) {
        var labels = new HashMap<>(sparkApp.getMetadata().getLabels());
        labels.put("blootech.co/tenant", this.identity.getAttribute("org"));
        //Check if a job already exists
        if (this.getJobs(labels).stream().anyMatch(s ->
                {
                    var state = s.getStatus();
                    if(state == null){
                        // The operator has a delay before applying the status so there are a period of time (4, 5 seconds)
                        // where is null so better check it
                        return true;
                    }
                    return state.applicationState.state == SparkApplicationStatus.ApplicationStateType.RUNNING ||
                            state.applicationState.state == SparkApplicationStatus.ApplicationStateType.SUBMITTED;
                }

        )){
            /*
             * This is a bad implementation, kubernetes lets query by labels but not by spec fields, so is not easy to get
             * the state given only the labels, in low quantities is not that bad considering the old ones are deleted after
             * 2 days but this is not a good implementation nonetheless
             * TODO better implement this
             */
            throw new ApiException("JOB_ALREADY_RUNNING", "Job already running", Response.Status.CONFLICT);
        }
        sparkApp.getMetadata().setLabels(labels);
        this.k8s.resource(sparkApp).inNamespace(this.config.namespace()).createOr(NonDeletingOperation::update);

        // Emit a job-started counter so we can track submissions per tenant / job type
        String tenant = labels.getOrDefault(K8SLabels.BLOO_TENANT, "unknown");
        String jobType = labels.getOrDefault(K8SLabels.BLOOQUALITY_JOB_TYPE, "unknown");
        Counter.builder("blooquality_job_started_total")
                .description("Total number of Spark jobs submitted per tenant and job type")
                .tag("tenant", tenant)
                .tag("job_type", jobType)
                .register(registry)
                .increment();
    }

    protected List<SparkApplication> getJobs(@NotNull Map<String, String> labels) {
        return this.k8s.resources(SparkApplication.class).inNamespace(this.config.namespace())
                .withLabel("blootech.co/tenant", this.identity.getAttribute("org")) // always have the tenant no matter what
                .withLabels(labels)
                .list(50, null) // TODO delete hardcoded value adn deprecated use
                .getItems();
    }

    /**
     * Get the job status avoiding sensible metadata for the front
     * @apiNote kubernetes doesn't support pagination on the normal sense, it kinda does on other more complicated ways,
     * but for the time being a hardcoded limit of 50 is good enough
     */
    public List<JobStatusResponse> getJobStatuses(@NotNull Map<String, String> labels){
        return this.getJobs(labels).stream().sorted(Comparator.comparing(
                SparkApplication::getMetadata,
                Comparator.comparing(ObjectMeta::getCreationTimestamp, Comparator.reverseOrder())
        )).filter(s -> s.getStatus()!= null).map(s -> JobStatusResponse.builder() // filter has to be done for the same reason as the other remark, the operator has a delay
                .sparkApplicationId(s.getStatus().sparkApplicationId)
                .state(s.getStatus().applicationState.state)
                .creationTimestamp(s.getMetadata().getCreationTimestamp())
                .build()
        ).toList();
    }

}
