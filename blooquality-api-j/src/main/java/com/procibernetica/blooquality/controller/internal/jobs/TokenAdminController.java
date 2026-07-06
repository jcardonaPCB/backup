package com.procibernetica.blooquality.controller.internal.jobs;

import com.procibernetica.blooquality.dto.request.process.TokenCreditRequest;
import com.procibernetica.blooquality.dto.response.process.TokenBalanceResponse;
import com.procibernetica.blooquality.dto.response.process.TokenBalanceWarningResponse;
import com.procibernetica.blooquality.dto.response.process.TokenTransactionResponse;
import com.procibernetica.blooquality.service.process.TokenBalanceService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;

import java.util.List;

/**
 * Admin endpoints for querying and managing the token balance of the authenticated tenant.
 * The tenant is always resolved from the JWT {@code org} claim — no path parameter needed.
 *
 * <ul>
 *   <li>GET  /internal/tokens         – current balance</li>
 *   <li>GET  /internal/tokens/history – transaction history (most recent first)</li>
 *   <li>POST /internal/tokens/credit  – manually top up the balance</li>
 * </ul>
 */
@Path("/internal/tokens")
@RolesAllowed("user")
@RunOnVirtualThread
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class TokenAdminController {

    @Inject
    TokenBalanceService tokenBalanceService;

    @GET
    public TokenBalanceResponse getBalance() {
        return tokenBalanceService.getBalance();
    }

    @GET
    @Path("/history")
    public List<TokenTransactionResponse> getHistory() {
        return tokenBalanceService.getTransactions();
    }

    @GET
    @Path("/warning")
    public TokenBalanceWarningResponse getWarning() {
        return tokenBalanceService.getBalanceWarning();
    }

    @POST
    @RolesAllowed("superadmin")
    @Path("/credit")
    public TokenBalanceResponse credit(@Valid TokenCreditRequest request) {
        return tokenBalanceService.creditTokens(request.amount, request.description);
    }
}
