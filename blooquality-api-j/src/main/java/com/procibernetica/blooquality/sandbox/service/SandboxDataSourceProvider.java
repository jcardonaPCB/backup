package com.procibernetica.blooquality.sandbox.service;

import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import com.procibernetica.blooquality.service.interfaces.DatabaseConfigProvider;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.config.inject.ConfigProperty;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

/**
 * Provides raw JDBC connections to the sandbox database.
 * This is intentionally separate from the Hibernate multi-tenant system because:
 * 1. Sandbox tables are dynamic (created from CSV uploads), not JPA entities
 * 2. We need DDL operations (CREATE TABLE, DROP TABLE) that don't map to Hibernate entities
 * 3. The sandbox DB schema ("tenant_data") is different from the tenant schema
 *
 * Connection credentials are fetched from etcd under /blooquality/config_db/{tenantId}.
 * Supports two authentication modes (same as InternalTenantConnectionResolver):
 *   - Normal postgres user/password (when user & pass are present in etcd)
 *   - Cloud SQL IAM authentication (when user & pass are absent in etcd)
 */
@ApplicationScoped
@JBossLog
public class SandboxDataSourceProvider {

    @Inject
    SandboxConfig sandboxConfig;

    @Inject
    DatabaseConfigProvider dbConfigProvider;

    @ConfigProperty(name = "gcp.iamuser", defaultValue = "blooquality-api@blooprod.iam")
    String gcpIamUser;

    /**
     * Get a new JDBC connection to the sandbox database.
     * Credentials are resolved from etcd using the sandbox tenant-id.
     * If etcd config contains user/pass → normal postgres auth.
     * If etcd config has no user/pass  → Cloud SQL IAM auth via socket factory.
     * Caller is responsible for closing the connection.
     */
    public Connection getConnection() throws SQLException {
        var dbConfig = dbConfigProvider.getDatabaseConfig(sandboxConfig.tenantId());
        var props = new Properties();

        if (dbConfig.user().isPresent() && dbConfig.pass().isPresent()) {
            // Normal postgres user/password authentication
            String jdbcUrl = String.format("jdbc:postgresql://%s:5432/%s?ssl=require",
                    dbConfig.host(), dbConfig.name());
            props.setProperty("user", dbConfig.user().get().getName());
            props.setProperty("password", new String(dbConfig.pass().get().getWord()));
            return DriverManager.getConnection(jdbcUrl, props);
        } else {
            // Cloud SQL IAM authentication
            // REF: https://cloud.google.com/sql/docs/postgres/iam-logins#java-jdbc
            String jdbcUrl = String.format("jdbc:postgresql:///%s", dbConfig.name());
            props.setProperty("user", gcpIamUser);
            props.setProperty("password", ""); // not used but required by driver
            props.setProperty("cloudSqlInstance", dbConfig.host());
            props.setProperty("socketFactory", "com.google.cloud.sql.postgres.SocketFactory");
            props.setProperty("enableIamAuth", "true");
            props.setProperty("sslmode", "disable");
            props.setProperty("cloudSqlRefreshStrategy", "lazy");
            return DriverManager.getConnection(jdbcUrl, props);
        }
    }

    /**
     * Ensure the sandbox schema exists.
     * Checks information_schema first to avoid running CREATE SCHEMA when the schema
     * already exists — important for Cloud SQL IAM auth where the service account
     * does not have CREATE privilege on the database but the schema was pre-created.
     */
    public void ensureSchemaExists(Connection conn) throws SQLException {
        try (var check = conn.prepareStatement(
                "SELECT 1 FROM information_schema.schemata WHERE schema_name = ?")) {
            check.setString(1, sandboxConfig.schema());
            if (check.executeQuery().next()) {
                return; // Schema already exists — nothing to do
            }
        }
        // Schema is absent (e.g. fresh local setup) — attempt to create it
        try (var stmt = conn.createStatement()) {
            stmt.execute("CREATE SCHEMA " + sandboxConfig.schema());
        }
    }
}

