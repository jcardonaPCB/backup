package com.procibernetica.blooquality.sandbox.service.process;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.dto.response.process.JobStatusResponse;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import io.fabric8.kubernetes.api.model.ObjectMeta;
import io.fabric8.kubernetes.client.KubernetesClient;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;

import java.util.Comparator;
import java.util.List;

/**
 * Job status service for sandbox users. Filters K8S jobs by the sandbox user UUID label.
 */
@ApplicationScoped
@JBossLog
public class SandboxJobStatusService {

    @Inject
    KubernetesClient k8s;

    @Inject
    JobsConfig config;

    @Inject
    SandboxContext sandboxContext;

    public List<JobStatusResponse> getJobStatuses(JobType type) {
        String userUuid = sandboxContext.getUserUuid();
        var items = k8s.resources(SparkApplication.class)
                .inNamespace(config.namespace())
                .withLabel(K8SLabels.BLOOQUALITY_SANDBOX_USER, userUuid)
                .withLabel(K8SLabels.BLOOQUALITY_JOB_TYPE, type.toString().toLowerCase())
                .list(50, null)
                .getItems();

        return items.stream()
                .sorted(Comparator.comparing(
                        SparkApplication::getMetadata,
                        Comparator.comparing(ObjectMeta::getCreationTimestamp, Comparator.reverseOrder())
                ))
                .filter(s -> s.getStatus() != null)
                .map(s -> JobStatusResponse.builder()
                        .sparkApplicationId(s.getStatus().sparkApplicationId)
                        .state(s.getStatus().applicationState.state)
                        .creationTimestamp(s.getMetadata().getCreationTimestamp())
                        .build()
                ).toList();
    }
}

