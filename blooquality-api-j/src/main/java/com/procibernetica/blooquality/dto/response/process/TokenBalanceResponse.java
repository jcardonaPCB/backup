package com.procibernetica.blooquality.dto.response.process;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.Instant;

@AllArgsConstructor
@NoArgsConstructor
@Builder
public class TokenBalanceResponse {
    public BigDecimal balance;
    public Instant updatedAt;
}
