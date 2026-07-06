package com.procibernetica.blooquality.service.process;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import com.procibernetica.blooquality.dto.request.process.JobCompleteRequest;
import com.procibernetica.blooquality.dto.response.process.TokenBalanceResponse;
import com.procibernetica.blooquality.dto.response.process.TokenBalanceWarningResponse;
import com.procibernetica.blooquality.dto.response.process.TokenTransactionResponse;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.entity.tokens.TokenBalance;
import com.procibernetica.blooquality.entity.tokens.TokenTransaction;
import com.procibernetica.blooquality.entity.tokens.TransactionTypeEnum;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.repository.internal.tokens.TokenBalanceRepository;
import com.procibernetica.blooquality.repository.internal.tokens.TokenTransactionRepository;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;

/**
 * Manages token balances for the tenant that owns the current database connection.
 * The tenant is NEVER passed as a parameter — it is always resolved from the
 * Keycloak JWT {@code org} claim via {@code SecurityIdentity} and routed to the
 * correct isolated PostgreSQL database by {@code InternalTenantResolver} + etcd.
 *
 * <p><strong>Dummy cost formula (placeholder) — replace with regression once data is ready:</strong>
 * <ul>
 *   <li>DIAGNOSIS   : {@code 10 + durationSeconds * 0.05}</li>
 *   <li>PROFILING   : {@code 15 + durationSeconds * 0.07}</li>
 *   <li>REMEDIATION : {@code 25 + durationSeconds * 0.10}</li>
 * </ul>
 */
@ApplicationScoped
@JBossLog
public class TokenBalanceService {

    private static final Map<JobType, BigDecimal> MIN_REQUIRED = Map.of(
            JobType.DIAGNOSIS,   BigDecimal.valueOf(18),
            JobType.PROFILING,   BigDecimal.valueOf(7),
            JobType.REMEDIATION, BigDecimal.valueOf(25)
    );

    @Inject
    TokenBalanceRepository balanceRepository;

    @Inject
    TokenTransactionRepository transactionRepository;

    @Inject
    SecurityIdentity identity;

    @Inject
    MeterRegistry meterRegistry;

    // -------------------------------------------------------------------------
    // Helpers
    // -------------------------------------------------------------------------

    /** Extracts the tenant name from the authenticated JWT for logging purposes. */
    private String currentTenant() {
        return identity.getAttribute("org");
    }

    // -------------------------------------------------------------------------
    // Balance read
    // -------------------------------------------------------------------------

    public TokenBalanceResponse getBalance() {
        return balanceRepository.findBalance()
                .map(b -> TokenBalanceResponse.builder()
                        .balance(b.balance)
                        .updatedAt(b.updatedAt)
                        .build())
                .orElse(TokenBalanceResponse.builder()
                        .balance(BigDecimal.ZERO)
                        .build());
    }

    public List<TokenTransactionResponse> getTransactions() {
        return transactionRepository.findAllByDate().stream()
                .map(t -> TokenTransactionResponse.builder()
                        .id(t.id)
                        .jobName(t.jobName)
                        .jobType(t.jobType)
                        .transactionType(t.transactionType)
                        .amount(t.amount)
                        .balanceAfter(t.balanceAfter)
                        .description(t.description)
                        .createdAt(t.createdAt)
                        .cpuMillicoreSeconds(t.cpuMillicoreSeconds)
                        .memMibSeconds(t.memMibSeconds)
                        .durationSeconds(t.durationSeconds)
                        .build())
                .toList();
    }

    /**
     * Returns warning status and details if balance has crossed the 20% threshold.
     * Frontend should poll this endpoint to display UI warnings.
     */
    public TokenBalanceWarningResponse getBalanceWarning() {
        TokenBalance balance = balanceRepository.findBalance().orElse(null);
        
        if (balance == null || !balance.balanceWarning) {
            // No warning — return false with null values
            return TokenBalanceWarningResponse.builder()
                    .warn(false)
                    .lastCredit(null)
                    .balance(null)
                    .build();
        }

        // Warning active — fetch last credit amount and current balance
        BigDecimal lastCreditAmount = transactionRepository.findAllByDate().stream()
                .filter(t -> t.transactionType == TransactionTypeEnum.CREDIT)
                .findFirst()
                .map(t -> t.amount)
                .orElse(null);

        return TokenBalanceWarningResponse.builder()
                .warn(true)
                .lastCredit(lastCreditAmount)
                .balance(balance.balance)
                .build();
    }

    // -------------------------------------------------------------------------
    // Pre-launch balance gate
    // -------------------------------------------------------------------------

    /**
     * Throws HTTP 402 if the tenant does not have enough tokens to start a job.
     * Read-only — no deduction happens here.
     */
    public void checkBalance(JobType jobType) {
        BigDecimal minRequired = MIN_REQUIRED.getOrDefault(jobType, BigDecimal.ZERO);
        BigDecimal currentBalance = balanceRepository.findBalance()
                .map(b -> b.balance)
                .orElse(BigDecimal.ZERO);

        if (currentBalance.compareTo(minRequired) < 0) {
            String tenant = currentTenant();
            log.warnf("Tenant %s insufficient balance (%.4f) for %s job (min: %.4f)",
                    tenant, currentBalance, jobType, minRequired);
            throw ApiException.builder()
                    .code("INSUFFICIENT_TOKEN_BALANCE")
                    .message("Insufficient balance %.4f – at least %.4f tokens required for a %s job"
                            .formatted(currentBalance, minRequired, jobType))
                    .status(Response.Status.PAYMENT_REQUIRED)
                    .build();
        }
    }

    // -------------------------------------------------------------------------
    // Post-completion deduction
    // -------------------------------------------------------------------------

    @Transactional
    public void deductTokens(JobType jobType, String jobName, BigDecimal cost,
                             JobCompleteRequest.CostData costData, String tenant) {
        TokenBalance balance = balanceRepository.findBalance()
                .orElseThrow(() -> ApiException.builder()
                        .code("TENANT_BALANCE_NOT_FOUND")
                        .message("No token balance record found for this tenant")
                        .status(Response.Status.NOT_FOUND)
                        .build());

        if (balance.balance.compareTo(cost) < 0) {
            throw ApiException.builder()
                    .code("INSUFFICIENT_TOKEN_BALANCE")
                    .message("Cannot deduct %.4f tokens (current balance: %.4f)"
                            .formatted(cost, balance.balance))
                    .status(Response.Status.PAYMENT_REQUIRED)
                    .build();
        }

        BigDecimal newBalance = balance.balance.subtract(cost).setScale(4, RoundingMode.HALF_UP);
        balance.balance = newBalance;
        balanceRepository.persist(balance);

        var tx = TokenTransaction.builder()
                .jobName(jobName)
                .jobType(jobType)
                .transactionType(TransactionTypeEnum.DEBIT)
                .amount(cost)
                .balanceAfter(newBalance)
                .cpuMillicoreSeconds(costData.cpuMillicoreSeconds)
                .memMibSeconds(BigDecimal.valueOf(costData.memMibSeconds))
                .durationSeconds(costData.durationSeconds)
                .description("Auto-debit after %s job completion".formatted(jobType.name().toLowerCase()))
                .build();
        transactionRepository.persist(tx);

        // Check if balance crossed 20% threshold from last CREDIT
        checkAndEmitThresholdAlert(newBalance, tenant);

        log.infof("Deducted %.4f tokens from tenant %s for %s job '%s'. New balance: %.4f",
                cost, tenant, jobType, jobName, newBalance);
    }

    /**
     * Emits a custom metric if balance ≤ 20% of most recent CREDIT amount.
     * GCP Monitoring Alert Policy watches for this metric.
     *
     * @param currentBalance current token balance after deduction
     * @param tenant         tenant name (passed explicitly since this may be called from @PermitAll routes without JWT)
     */
    private void checkAndEmitThresholdAlert(BigDecimal currentBalance, String tenant) {
        BigDecimal lastCreditBalance = transactionRepository.findAllByDate().stream()
                .filter(t -> t.transactionType == TransactionTypeEnum.CREDIT)
                .findFirst()
                .map(t -> t.balanceAfter)
                .orElse(null);

        if (lastCreditBalance != null) {
            BigDecimal thresholdBalance = lastCreditBalance.multiply(BigDecimal.valueOf(0.20));
            if (currentBalance.compareTo(thresholdBalance) <= 0 && currentBalance.compareTo(BigDecimal.ZERO) > 0) {
                // Emit metric — GCP Monitoring scrapes this
                meterRegistry.counter(
                        "blooquality_token_balance_threshold",
                        Tags.of("tenant", tenant)
                ).increment();

                log.warnf("⚠️ THRESHOLD ALERT: Tenant %s balance %.4f ≤ 20%% of credit (%.4f)",
                        tenant, currentBalance, thresholdBalance);
            }
        }
    }

    // -------------------------------------------------------------------------
    // Manual credit (admin top-up)
    // -------------------------------------------------------------------------

    @Transactional
    public TokenBalanceResponse creditTokens(BigDecimal amount, String description) {
        TokenBalance balance = balanceRepository.findBalance()
                .orElseGet(() -> {
                    var b = TokenBalance.builder()
                            .balance(BigDecimal.ZERO)
                            .balanceWarning(false)
                            .build();
                    balanceRepository.persist(b);
                    return b;
                });

        BigDecimal newBalance = balance.balance.add(amount).setScale(4, RoundingMode.HALF_UP);
        balance.balance = newBalance;

        // Reset warning flag when credits are added (user topped up)
        balance.balanceWarning = false;

        balanceRepository.persist(balance);

        var tx = TokenTransaction.builder()
                .jobName(null)
                .jobType(null)           // null — credits are not tied to a job type
                .transactionType(TransactionTypeEnum.CREDIT)
                .amount(amount)
                .balanceAfter(newBalance)
                .description(description != null ? description : "Manual credit")
                .build();
        transactionRepository.persist(tx);

        log.infof("Credited %.4f tokens to tenant %s. New balance: %.4f",
                amount, currentTenant(), newBalance);

        return TokenBalanceResponse.builder()
                .balance(newBalance)
                .updatedAt(balance.updatedAt)
                .build();
    }
}
