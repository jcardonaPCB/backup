package com.procibernetica.blooquality.sandbox.service;

import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import io.quarkus.scheduler.Scheduled;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;

import java.sql.SQLException;
import java.util.ArrayList;

/**
 * Scheduled cleanup job that removes sandbox tables owned by users registered more than
 * 24 hours ago. Runs every 6 hours by default.
 *
 * Uses bq_internal.sandbox_users.created_at to determine table age, which is fully
 * compatible with Cloud SQL IAM auth (avoids pg_stat_file which requires superuser).
 *
 * Table naming convention: {name}_{uuid_no_dashes}
 * So a table belongs to user X when its name ends with X's UUID (dashes removed).
 */
@ApplicationScoped
@JBossLog
public class SandboxCleanupService {

    @Inject
    SandboxConfig sandboxConfig;

    @Inject
    SandboxDataSourceProvider dataSourceProvider;

    /**
     * Remove all sandbox tables belonging to users that registered more than 24 hours ago.
     */
    @Scheduled(cron = "0 0 */6 * * ?", concurrentExecution = Scheduled.ConcurrentExecution.SKIP)
    public void cleanupOldTables() {
        log.info("Starting sandbox cleanup job...");
        String schema = sandboxConfig.schema();
        try (var conn = dataSourceProvider.getConnection()) {
            var tablesToDrop = new ArrayList<String>();

            // Find all tables in the sandbox schema whose owning user registered > 24h ago.
            // Tables are named: {anything}_{user_uuid_without_dashes}
            // We join pg_tables against sandbox_users by matching the UUID suffix.
            try (var stmt = conn.prepareStatement("""
                    SELECT pt.tablename
                    FROM pg_tables pt
                    JOIN bq_internal.sandbox_users su
                        ON pt.tablename LIKE '%' || REPLACE(su.user_id::text, '-', '')
                    WHERE pt.schemaname = ?
                    AND su.created_at < now() - INTERVAL '24 hours'
                    """)) {
                stmt.setString(1, schema);
                var rs = stmt.executeQuery();
                while (rs.next()) {
                    tablesToDrop.add(rs.getString("tablename"));
                }
            }

            for (String table : tablesToDrop) {
                try (var dropStmt = conn.createStatement()) {
                    dropStmt.execute("DROP TABLE IF EXISTS %s.\"%s\"".formatted(schema, table));
                    log.infof("Cleanup: dropped sandbox table %s.%s", schema, table);
                }
            }

            if (!tablesToDrop.isEmpty()) {
                log.infof("Sandbox cleanup completed: dropped %d tables", tablesToDrop.size());
            } else {
                log.info("Sandbox cleanup: no tables to drop");
            }
        } catch (SQLException e) {
            log.errorf(e, "Sandbox cleanup job failed");
        }
    }
}
