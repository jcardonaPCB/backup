package com.procibernetica.blooquality.sandbox.security;

import com.procibernetica.blooquality.exception.ApiException;
import io.jsonwebtoken.ExpiredJwtException;
import io.jsonwebtoken.JwtException;
import jakarta.inject.Inject;
import jakarta.ws.rs.container.ContainerRequestContext;
import jakarta.ws.rs.container.ContainerRequestFilter;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.Provider;
import lombok.extern.jbosslog.JBossLog;

/**
 * JAX-RS filter that intercepts all /sandbox/** requests to validate the JWT token.
 * Skips the /sandbox/register endpoint (no token needed for registration).
 * Populates the request-scoped {@link SandboxContext} with UUID and email from the JWT.
 */
@Provider
@JBossLog
public class SandboxRequestFilter implements ContainerRequestFilter {

    private static final String SANDBOX_PATH_PREFIX = "sandbox";
    private static final String REGISTER_PATH = "sandbox/register";
    private static final String TOKEN_HEADER = "X-Sandbox-Token";

    @Inject
    SandboxContext sandboxContext;

    @Inject
    SandboxJwtService jwtService;

    @Override
    public void filter(ContainerRequestContext requestContext) {
        var path = requestContext.getUriInfo().getPath();
        // Normalize: strip leading slash so both "/sandbox/..." and "sandbox/..." match
        if (path.startsWith("/")) {
            path = path.substring(1);
        }
        if (!path.startsWith(SANDBOX_PATH_PREFIX)) {
            return; // Not a sandbox request, skip
        }

        // Skip token validation for the register endpoint
        if (path.equals(REGISTER_PATH) || path.equals(REGISTER_PATH + "/")) {
            return;
        }

        var tokenHeader = requestContext.getHeaderString(TOKEN_HEADER);
        if (tokenHeader == null || tokenHeader.isBlank()) {
            throw ApiException.builder()
                    .code("SANDBOX_MISSING_TOKEN")
                    .message("X-Sandbox-Token header is required for sandbox endpoints")
                    .status(Response.Status.UNAUTHORIZED)
                    .build();
        }

        // Strip "Bearer " prefix if present
        String token = tokenHeader.startsWith("Bearer ") ? tokenHeader.substring(7) : tokenHeader;

        try {
            var claims = jwtService.parseToken(token);
            String userUuid = jwtService.extractUserUuid(claims);
            String email = jwtService.extractEmail(claims);

            sandboxContext.setUserUuid(userUuid);
            sandboxContext.setEmail(email);
            log.debugf("SandboxRequestFilter: set userUuid=%s, email=%s for path=%s", userUuid, email, path);
        } catch (ExpiredJwtException e) {
            throw ApiException.builder()
                    .code("SANDBOX_TOKEN_EXPIRED")
                    .message("Sandbox token has expired, please register again")
                    .status(Response.Status.UNAUTHORIZED)
                    .build();
        } catch (JwtException e) {
            throw ApiException.builder()
                    .code("SANDBOX_INVALID_TOKEN")
                    .message("Invalid sandbox token")
                    .status(Response.Status.UNAUTHORIZED)
                    .build();
        }
    }
}

