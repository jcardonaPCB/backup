package com.procibernetica.blooquality.service.gcp;

import jakarta.enterprise.context.ApplicationScoped;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.config.inject.ConfigProperty;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;

@ApplicationScoped
@JBossLog
public class GcpIdentityTokenService {

    private static final String METADATA_URL =
            "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=";
    private static final int REFRESH_BEFORE_SECONDS = 300;

    @ConfigProperty(name = "catalog.url", defaultValue = "")
    String catalogUrl;

    private volatile String cachedToken;
    private volatile Instant tokenExpiry = Instant.EPOCH;

    public Optional<String> getToken() {
        if (isValid()) {
            return Optional.of(cachedToken);
        }
        return fetchAndCache();
    }

    private boolean isValid() {
        return cachedToken != null
                && Instant.now().plusSeconds(REFRESH_BEFORE_SECONDS).isBefore(tokenExpiry);
    }

    private synchronized Optional<String> fetchAndCache() {
        if (isValid()) {
            return Optional.of(cachedToken);
        }
        if (catalogUrl == null || catalogUrl.isBlank()) {
            log.warn("catalog.url not configured — skipping identity token fetch");
            return Optional.empty();
        }
        try {
            HttpClient client = HttpClient.newHttpClient();
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(METADATA_URL + catalogUrl))
                    .header("Metadata-Flavor", "Google")
                    .GET()
                    .build();
            HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                log.warnf("Metadata server returned %d — Bearer token unavailable", response.statusCode());
                return Optional.empty();
            }
            String token = response.body().trim();
            Instant expiry = extractExpiry(token);
            cachedToken = token;
            tokenExpiry = expiry;
            log.debugf("GCP identity token refreshed, expires at %s", expiry);
            return Optional.of(token);
        } catch (Exception e) {
            log.warnf("Could not reach metadata server (%s) — trying gcloud fallback", e.getMessage());
            return fetchFromGcloud();
        }
    }

    private Optional<String> fetchFromGcloud() {
        try {
            Process process = new ProcessBuilder("gcloud", "auth", "print-identity-token")
                    .redirectErrorStream(true)
                    .start();
            String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8).trim();
            int exitCode = process.waitFor();
            if (exitCode != 0 || output.isBlank() || output.startsWith("ERROR")) {
                log.warnf("gcloud fallback failed: %s", output);
                return Optional.empty();
            }
            Instant expiry = extractExpiry(output);
            cachedToken = output;
            tokenExpiry = expiry;
            log.debug("GCP identity token obtained via gcloud fallback");
            return Optional.of(output);
        } catch (Exception e) {
            log.warnf("gcloud fallback unavailable (%s) — running without Bearer token", e.getMessage());
            return Optional.empty();
        }
    }

    private Instant extractExpiry(String jwt) {
        try {
            String[] parts = jwt.split("\\.");
            if (parts.length < 2) return Instant.now().plusSeconds(3600);
            byte[] decoded = Base64.getUrlDecoder().decode(padBase64(parts[1]));
            String payload = new String(decoded, StandardCharsets.UTF_8);
            int expIdx = payload.indexOf("\"exp\":");
            if (expIdx < 0) return Instant.now().plusSeconds(3600);
            int start = expIdx + 6;
            int end = start;
            while (end < payload.length() && Character.isDigit(payload.charAt(end))) end++;
            long exp = Long.parseLong(payload.substring(start, end));
            return Instant.ofEpochSecond(exp);
        } catch (Exception e) {
            return Instant.now().plusSeconds(3600);
        }
    }

    private String padBase64(String s) {
        int rem = s.length() % 4;
        if (rem == 0) return s;
        return s + "=".repeat(4 - rem);
    }
}
