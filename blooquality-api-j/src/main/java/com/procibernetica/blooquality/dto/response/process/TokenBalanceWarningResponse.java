package com.procibernetica.blooquality.dto.response.process;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;

/**
 * Response DTO for the token balance warning endpoint.
 * Indicates whether a tenant should be warned about low balance (≤20% threshold).
 */
@AllArgsConstructor
@NoArgsConstructor
@Builder
public class TokenBalanceWarningResponse {

    /** True if balance has crossed the 20% threshold and warning should be shown. */
    public boolean warn;

    /** Amount of the most recent CREDIT transaction — null if warn=false. */
    public BigDecimal lastCredit;

    /** Current token balance — null if warn=false. */
    public BigDecimal balance;
}

