package com.procibernetica.blooquality.dto.request.process;

import com.procibernetica.blooquality.entity.internal.JobType;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

/**
 * Request body sent by a Spark pod to POST /internal/jobs/complete once a job finishes.
 * The tenant is resolved automatically from the Keycloak JWT {@code org} claim —
 * no {@code tenantId} field is needed in the payload.
 */
@AllArgsConstructor
@NoArgsConstructor
@Builder
public class JobCompleteRequest {

    /** Kubernetes SparkApplication name — used for audit trail in token_transactions. */
    public String jobName;

    @NotNull
    public JobType jobType;

    @NotNull
    @Valid
    public CostData costData;

    @AllArgsConstructor
    @NoArgsConstructor
    @Builder
    public static class CostData {
        @Min(0)
        public long cpuMillicoreSeconds;
        @Min(0)
        public double memMibSeconds;
        @Min(0)
        public long durationSeconds;
    }
}
