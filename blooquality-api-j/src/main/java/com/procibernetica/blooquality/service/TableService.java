package com.procibernetica.blooquality.service;

import com.procibernetica.blooquality.repository.internal.parameterization.SourceRepository;
import io.smallrye.common.constraint.NotNull;
import io.smallrye.mutiny.tuples.Tuple2;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.persistence.EntityManager;
import jakarta.transaction.Transactional;

import java.util.List;

@ApplicationScoped
public class TableService {

    @Inject
    EntityManager em;

    @Inject
    SourceRepository sourceRepository;

    /**
     * Get the available tables on the tenant schema, asumming the schema is 'tenant_data' always
     * The query avoids the system tables from postgres and checks the source table to avoid duplicates
     * the source must be unique, it makes no sense to add the same source multiple times.
     * the query should support hundreds before overhead, change and do a manual filtering here if that expands
     * @return List of string with "suitable"
     */
    @Transactional
    @SuppressWarnings("unchecked")
    public List<String> getTables(){
        var active = this.sourceRepository.getActiveTables();
        return this.em.createNativeQuery("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'tenant_data'
            AND tablename NOT LIKE 'pg_toast_%'
            AND (coalesce(:names) is NULL OR tablename not in :names);
        """).setParameter("names", active).getResultList();
    }

    /**
     * Estimates the row count of a table in the tenant_data schema using the PostgreSQL catalog
     * (pg_class.reltuples). This is an instant read — no sequential scan — and is accurate enough
     * to make executor-scaling decisions.  Values are updated automatically by ANALYZE / autovacuum.
     * @param sourceTable table name (already validated to exist in tenant_data at source-creation time)
     * @return estimated row count; returns 0 if the table has never been analyzed (-1 in pg_class)
     */
    @Transactional
    @SuppressWarnings("unchecked")
    public long estimateTableRowCount(String sourceTable) {
        Object result = this.em.createNativeQuery("""
            SELECT COALESCE(c.reltuples::bigint, 0)
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'tenant_data'
            AND c.relname = :tableName
        """).setParameter("tableName", sourceTable).getSingleResult();
        long estimate = ((Number) result).longValue();
        return Math.max(estimate, 0); // reltuples is -1 for never-analyzed tables → treat as 0 (SMALL)
    }

    /**
     * Get columns with its datatype
     * @param tablename Name of the table to query in the tenant_data schema ONLY
     */
    @SuppressWarnings("unchecked")
    public List<Tuple2<String, String>> getTableColumns(@NotNull String tablename){
        List<Object[]> rows = this.em.createNativeQuery("""
             SELECT a.attname as column_name,
                    pg_catalog.format_type(a.atttypid, a.atttypmod) as data_type
             FROM pg_catalog.pg_attribute a
             JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
             JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = 'tenant_data'
             AND c.relname = :tablename
             AND a.attnum > 0
             AND NOT a.attisdropped
             ORDER BY a.attnum
        """).setParameter("tablename", tablename).getResultList();
        return rows.stream()
                .map(row -> Tuple2.of((String) row[0], (String) row[1]))
                .toList();
    }

}
