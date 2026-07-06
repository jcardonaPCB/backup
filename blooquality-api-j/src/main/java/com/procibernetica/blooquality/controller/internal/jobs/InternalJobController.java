package com.procibernetica.blooquality.controller.internal.jobs;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.dto.request.process.JobCompleteRequest;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.service.process.SparkJobCompletionService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.PermitAll;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/**
 * Internal endpoint called by Spark pods when a job completes.
 *
 * <p>The Spark pod authenticates using a <strong>Google ID token</strong> obtained
 * from the GCE metadata server (no Keycloak involved). The token is passed via
 * the custom header {@code X-Google-Id-Token} — intentionally NOT using the standard
 * {@code Authorization: Bearer} header, because Quarkus proactive authentication
 * would intercept it and attempt Keycloak validation, rejecting a Google token
 * with HTTP 401 before this controller is ever reached.
 *
 * <p>The token is validated against Google's {@code tokeninfo} endpoint and the
 * {@code email} claim must match {@code jobs.db-iam-user} / env var
 * {@code JOBS_DB_IAM_USER} (appended with {@code .gserviceaccount.com}).
 */
@Path("/internal/jobs")
@PermitAll
@RunOnVirtualThread
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
@JBossLog
public class InternalJobController {

    /** Custom header used to pass the Google ID token. Using a non-standard header
     *  prevents Quarkus OIDC proactive auth from intercepting and rejecting it. */
    public static final String GOOGLE_ID_TOKEN_HEADER = "X-Google-Id-Token";

    /**
     * Custom header carrying the tenant name.
     * Required so {@code InternalTenantResolver} can route the request to the
     * correct per-tenant PostgreSQL database — the request carries no Keycloak JWT.
     */
    public static final String BLOO_TENANT_HEADER = "X-Bloo-Tenant";

    private static final String GOOGLE_TOKENINFO_URL =
            "https://oauth2.googleapis.com/tokeninfo?id_token=";

    private static final HttpClient HTTP_CLIENT = HttpClient.newHttpClient();

    @Inject
    SparkJobCompletionService sparkJobCompletionService;

    @Inject
    JobsConfig jobsConfig;

    @Inject
    ObjectMapper objectMapper;

    /**
     * Called by a Spark pod when a job finishes.
     *
     * <p>Required headers:
     * <ul>
     *   <li>{@code X-Google-Id-Token} — Google ID token obtained from the GCE metadata server
     *       with {@code BLOOQUALITY_API_URL} as the audience.</li>
     *   <li>{@code X-Bloo-Tenant} — tenant name (e.g. {@code procibernetica}), used to route
     *       the request to the correct per-tenant database.</li>
     * </ul>
     *
     * @param googleIdToken Google ID token from {@code X-Google-Id-Token}
     * @param tenant        tenant name from {@code X-Bloo-Tenant}
     * @param request       completion payload (jobName, jobType, costData)
     * @return 204 No Content on success
     */
    @POST
    @Path("/complete")
    public Response complete(
            @HeaderParam(GOOGLE_ID_TOKEN_HEADER) String googleIdToken,
            @HeaderParam(BLOO_TENANT_HEADER) String tenant,
            @Valid JobCompleteRequest request) {

        if (tenant == null || tenant.isBlank()) {
            throw ApiException.builder()
                    .code("MISSING_TENANT")
                    .message("X-Bloo-Tenant header is required")
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }
        validateGoogleIdToken(googleIdToken);
        sparkJobCompletionService.handleJobComplete(request, tenant);
        return Response.noContent().build();
    }

    // -------------------------------------------------------------------------

    /**
     * Validates a Google ID token via Google's {@code tokeninfo} endpoint and
     * confirms the {@code email} claim matches the configured Spark service account
     * ({@code jobs.db-iam-user} / {@code JOBS_DB_IAM_USER}).
     *
     * @param googleIdToken raw token value from the {@code X-Google-Id-Token} header
     * @throws ApiException HTTP 401 if missing/invalid, HTTP 403 if wrong SA
     */
    private void validateGoogleIdToken(String googleIdToken) {
        // 1. Check header is present
        if (googleIdToken == null || googleIdToken.isBlank()) {
            throw ApiException.builder()
                    .code("MISSING_ID_TOKEN")
                    .message("X-Google-Id-Token header is required")
                    .status(Response.Status.UNAUTHORIZED)
                    .build();
        }
        String stripped = googleIdToken.strip();
        String idToken = stripped.startsWith("Bearer ") ? stripped.substring(7).strip() : stripped;

        // 2. Validate with Google tokeninfo
        JsonNode tokenInfo;
        try {
            HttpRequest req = HttpRequest.newBuilder()
                    .uri(URI.create(GOOGLE_TOKENINFO_URL + idToken))
                    .GET()
                    .build();

            HttpResponse<String> resp =
                    HTTP_CLIENT.send(req, HttpResponse.BodyHandlers.ofString());

            if (resp.statusCode() != 200) {
                log.warnf("Google tokeninfo rejected ID token — HTTP %d: %s",
                        resp.statusCode(), resp.body());
                throw ApiException.builder()
                        .code("INVALID_ID_TOKEN")
                        .message("The provided Google ID token is invalid or expired")
                        .status(Response.Status.UNAUTHORIZED)
                        .build();
            }

            tokenInfo = objectMapper.readTree(resp.body());

        } catch (ApiException e) {
            throw e;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            log.errorf(e, "Thread interrupted while calling Google tokeninfo");
            throw ApiException.builder()
                    .code("TOKEN_VALIDATION_ERROR")
                    .message("Could not validate Google ID token — request interrupted")
                    .status(Response.Status.INTERNAL_SERVER_ERROR)
                    .build();
        } catch (Exception e) {
            log.errorf(e, "Failed to reach Google tokeninfo endpoint");
            throw ApiException.builder()
                    .code("TOKEN_VALIDATION_ERROR")
                    .message("Could not validate Google ID token — tokeninfo unreachable")
                    .status(Response.Status.INTERNAL_SERVER_ERROR)
                    .build();
        }

        // 3. Check email claim matches configured Spark SA
        String email    = tokenInfo.path("email").asText(null);
        String expected = jobsConfig.dbIamUser() + ".gserviceaccount.com";

        if (!expected.equals(email)) {
            log.warnf("Rejected /internal/jobs/complete — token email '%s' != expected SA '%s'",
                    email, expected);
            throw ApiException.builder()
                    .code("FORBIDDEN_CALLER")
                    .message("Only the Spark service account is authorised to call this endpoint")
                    .status(Response.Status.FORBIDDEN)
                    .build();
        }

        log.debugf("Google ID token validated — Spark SA: %s", email);
    }
}
