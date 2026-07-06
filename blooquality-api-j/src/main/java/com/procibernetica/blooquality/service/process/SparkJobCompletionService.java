package com.procibernetica.blooquality.service.process;

import com.procibernetica.blooquality.dto.request.process.JobCompleteRequest;
import com.procibernetica.blooquality.entity.internal.JobType;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Handles the Spark pod callback when a job completes, computing the token cost
 * and delegating the deduction to {@link TokenBalanceService}.
 * The tenant is resolved implicitly from the JWT {@code org} claim — no
 * {@code tenantId} is required in the request payload.
 *
 * <h3>Cost formula (PLACEHOLDER — replace coefficients once regression is complete)</h3>
 * <pre>
 *   cost = BASE[jobType]
 *        + cpuMillicoreSeconds * 0.001
 *        + memMibSeconds       * 0.0001
 *        + durationSeconds     * DURATION_COEFF[jobType]
 * </pre>
 * All three raw metrics are persisted in {@code token_transactions} so you can
 * export the data and run a multiple linear regression to derive real coefficients.
 */
@ApplicationScoped
@JBossLog
public class SparkJobCompletionService {

    private static final BigDecimal BASE_DIAGNOSIS   = BigDecimal.valueOf(18);
    private static final BigDecimal BASE_PROFILING   = BigDecimal.valueOf(10);
    private static final BigDecimal BASE_REMEDIATION = BigDecimal.valueOf(25);

    private static final BigDecimal DURATION_COEFF_DIAGNOSIS   = BigDecimal.valueOf(0.05);
    private static final BigDecimal DURATION_COEFF_PROFILING   = BigDecimal.valueOf(0.07);
    private static final BigDecimal DURATION_COEFF_REMEDIATION = BigDecimal.valueOf(0.10);

    // Shared resource weights — same across job types; only base + duration sensitivity differ.
    // Replace with regression coefficients once you have enough data.
    private static final BigDecimal CPU_WEIGHT = BigDecimal.valueOf(0.001);   // per millicore-second
    private static final BigDecimal MEM_WEIGHT = BigDecimal.valueOf(0.0001);  // per MiB-second

    @Inject
    TokenBalanceService tokenBalanceService;

    public void handleJobComplete(JobCompleteRequest request, String tenant) {
        BigDecimal cost = calculateCost(request.jobType, request.costData);
        log.infof("Job '%s' (type=%s) completed — cpu=%d mc·s  mem=%.1f MiB·s  duration=%ds  cost=%.4f tokens",
                request.jobName, request.jobType,
                request.costData.cpuMillicoreSeconds,
                request.costData.memMibSeconds,
                request.costData.durationSeconds,
                cost);
        tokenBalanceService.deductTokens(request.jobType, request.jobName, cost, request.costData, tenant);
    }

    BigDecimal calculateCost(JobType type, JobCompleteRequest.CostData data) {
        BigDecimal base;
        BigDecimal durationCoeff;

        switch (type) {
            case PROFILING -> {
                base = BASE_PROFILING;
                durationCoeff = DURATION_COEFF_PROFILING;
            }
            case REMEDIATION -> {
                base = BASE_REMEDIATION;
                durationCoeff = DURATION_COEFF_REMEDIATION;
            }
            default -> {
                base = BASE_DIAGNOSIS;
                durationCoeff = DURATION_COEFF_DIAGNOSIS;
            }
        }

        BigDecimal cpuCost      = BigDecimal.valueOf(data.cpuMillicoreSeconds).multiply(CPU_WEIGHT);
        BigDecimal memCost      = BigDecimal.valueOf(data.memMibSeconds).multiply(MEM_WEIGHT);
        BigDecimal durationCost = BigDecimal.valueOf(data.durationSeconds).multiply(durationCoeff);

        return base.add(cpuCost).add(memCost).add(durationCost)
                   .setScale(4, RoundingMode.HALF_UP);
    }
}
