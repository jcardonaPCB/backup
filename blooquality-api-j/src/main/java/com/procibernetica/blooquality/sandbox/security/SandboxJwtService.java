package com.procibernetica.blooquality.sandbox.security;

import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;
import java.util.UUID;

/**
 * Service for generating and validating sandbox JWT tokens.
 * Tokens contain the sandbox user UUID (sub) and email, signed with HMAC-SHA256.
 */
@ApplicationScoped
@JBossLog
public class SandboxJwtService {

    private static final String CLAIM_EMAIL = "email";

    @Inject
    SandboxConfig sandboxConfig;

    /**
     * Generate a signed JWT for a sandbox user.
     *
     * @param userUuid the sandbox user UUID
     * @param email    the user's email
     * @return signed JWT string
     */
    public String generateToken(UUID userUuid, String email) {
        var now = Instant.now();
        var expiration = now.plus(sandboxConfig.jwt().expirationHours(), ChronoUnit.HOURS);

        return Jwts.builder()
                .subject(userUuid.toString())
                .claim(CLAIM_EMAIL, email)
                .issuedAt(Date.from(now))
                .expiration(Date.from(expiration))
                .signWith(getSigningKey())
                .compact();
    }

    /**
     * Validate and parse a sandbox JWT token.
     *
     * @param token the JWT string
     * @return parsed claims
     * @throws JwtException if token is invalid, expired, or tampered with
     */
    public Claims parseToken(String token) {
        return Jwts.parser()
                .verifyWith(getSigningKey())
                .build()
                .parseSignedClaims(token)
                .getPayload();
    }

    /**
     * Extract the user UUID from a token's claims.
     */
    public String extractUserUuid(Claims claims) {
        return claims.getSubject();
    }

    /**
     * Extract the email from a token's claims.
     */
    public String extractEmail(Claims claims) {
        return claims.get(CLAIM_EMAIL, String.class);
    }

    private SecretKey getSigningKey() {
        byte[] keyBytes = sandboxConfig.jwt().secret().getBytes(StandardCharsets.UTF_8);
        return Keys.hmacShaKeyFor(keyBytes);
    }
}

