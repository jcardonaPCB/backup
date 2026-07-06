package com.procibernetica.blooquality.resources;

import io.quarkus.test.common.QuarkusTestResourceLifecycleManager;

import java.util.Map;

/**
 * Points tests at the docker-compose postgres already running on port 5433.
 * Start it with: docker-compose up -d postgres-test
 * No container is spawned — connection details are static and match docker-compose.yml.
 */
public class PostgresResource implements QuarkusTestResourceLifecycleManager {

    @Override
    public Map<String, String> start() {
        // Delegate to the already-running docker-compose postgres (see docker-compose.yml)
        return Map.of(
                "quarkus.datasource.jdbc.url", "jdbc:postgresql://localhost:5433/test",
                "quarkus.datasource.username", "test",
                "quarkus.datasource.password", "test"
        );
    }

    @Override
    public void stop() {
        // Nothing to stop — the docker-compose service is managed externally.
    }
}