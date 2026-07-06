package com.procibernetica.blooquality.dto.response.process;

import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.entity.tokens.TransactionTypeEnum;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.Instant;

@AllArgsConstructor
@NoArgsConstructor
@Builder
public class TokenTransactionResponse {
    public Long id;
    public String jobName;
    public JobType jobType;
    public TransactionTypeEnum transactionType;
    public BigDecimal amount;
    public BigDecimal balanceAfter;
    public String description;
    public Instant createdAt;
    /** Raw Spark resource metrics — null for CREDIT transactions. */
    public Long cpuMillicoreSeconds;
    public BigDecimal memMibSeconds;
    public Long durationSeconds;
}
