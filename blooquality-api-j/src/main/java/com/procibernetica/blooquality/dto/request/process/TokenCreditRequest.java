package com.procibernetica.blooquality.dto.request.process;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;

/**
 * Admin request to manually add tokens to the current tenant's balance.
 * The tenant is resolved from the authenticated JWT {@code org} claim.
 */
@AllArgsConstructor
@NoArgsConstructor
@Builder
public class TokenCreditRequest {

    @NotNull
    @DecimalMin(value = "0.0001", message = "amount must be greater than zero")
    public BigDecimal amount;

    public String description;
}
