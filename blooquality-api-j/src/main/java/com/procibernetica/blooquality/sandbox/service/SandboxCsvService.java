package com.procibernetica.blooquality.sandbox.service;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import com.procibernetica.blooquality.exception.ApiException;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Service responsible for:
 * - Parsing uploaded CSV/Excel files
 * - Creating tables in the sandbox database (schema "tenant_data")
 * - Populating tables with file data
 * - Listing tables owned by a specific sandbox user (by UUID)
 * - Deleting tables owned by a specific sandbox user
 *
 * Table naming convention: {sanitized_filename}_{uuid_no_dashes}
 * All tables are created in the "tenant_data" schema of the "sandbox" database.
 *
 * <h3>Supported file formats</h3>
 * <ul>
 *   <li><b>CSV</b> (.csv) — delimiter is auto-detected from the first line (comma, tab, semicolon, pipe)</li>
 *   <li><b>Excel</b> (.xlsx, .xls) — only the first sheet is read; formulas are evaluated; charts ignored</li>
 * </ul>
 */
@ApplicationScoped
@JBossLog
public class SandboxCsvService {

    /** Accepted file extensions (lower-case). */
    private static final Set<String> SUPPORTED_EXTENSIONS = Set.of("csv", "xlsx", "xls");

    private static final Pattern SAFE_NAME_PATTERN = Pattern.compile("[^a-zA-Z0-9_]");
    private static final int BATCH_SIZE = 500;

    /**
     * PostgreSQL silently truncates identifiers to 63 bytes.
     * We truncate sanitized column names to 59 characters before deduplication so that
     * the worst-case suffix "_999" still fits within the 63-char limit, and so that
     * two long names sharing the same first 63 characters are caught and de-duplicated
     * here in Java rather than colliding inside PostgreSQL at DDL time.
     */
    private static final int MAX_COL_NAME_LEN = 59;

    /**
     * Maximum number of columns accepted per upload.
     * Files with more columns than this limit will have the excess columns silently dropped.
     * This prevents extremely wide files (e.g. 900+ columns) from causing timeouts during
     * DDL execution and type-inference.
     */
    private static final int MAX_COLUMNS = 100;

    /**
     * Candidate CSV delimiters ordered by priority.
     * Tab is checked before semicolon because tab-separated files are very common (exports from
     * Windows tools, Bitwarden, etc.) and a tab is never ambiguous with field content.
     */
    private static final char[] DELIMITER_CANDIDATES = {',', '\t', ';', '|'};

    private static final DateTimeFormatter[] DATE_FORMATS = {
            DateTimeFormatter.ISO_LOCAL_DATE,           // yyyy-MM-dd
            DateTimeFormatter.ofPattern("dd/MM/yyyy"),
            DateTimeFormatter.ofPattern("yyyy/MM/dd"),
            DateTimeFormatter.ofPattern("dd-MM-yyyy"),
    };

    @Inject
    SandboxConfig sandboxConfig;

    @Inject
    SandboxDataSourceProvider dataSourceProvider;

    @Inject
    ColumnProfiler columnProfiler;

    @Inject
    SandboxExcelParser excelParser;

    @Inject
    JobsConfig jobsConfig;

    /**
     * Result of a file upload operation.
     */
    public record CsvUploadResult(
            String tableName,
            List<String> columns,
            long rowCount
    ) {}

    // ── Public API ───────────────────────────────────────────────────────────

    /**
     * Parse an uploaded file (CSV or Excel) and create a populated table in the sandbox database.
     *
     * @param inputStream the file content
     * @param fileName    original file name including extension (used for format detection and table naming)
     * @param userUuid    the sandbox user UUID
     * @param fileSize    size in bytes (used for the 3 MB limit check)
     * @return result with table name, column list, and row count
     * @throws ApiException on validation or processing errors
     */
    public CsvUploadResult uploadCsv(InputStream inputStream, String fileName, String userUuid, long fileSize) {
        if (fileSize > sandboxConfig.maxFileSize()) {
            throw ApiException.builder()
                    .code("SANDBOX_FILE_TOO_LARGE")
                    .message("File size exceeds the maximum allowed size of %d bytes".formatted(sandboxConfig.maxFileSize()))
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }

        String extension = getExtension(fileName);
        if (!SUPPORTED_EXTENSIONS.contains(extension)) {
            throw ApiException.builder()
                    .code("SANDBOX_UNSUPPORTED_FORMAT")
                    .message("Unsupported file type '%s'. Accepted formats: CSV, XLSX, XLS.".formatted(extension.toUpperCase()))
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }

        String tableName = buildTableName(fileName, userUuid);
        String schema = sandboxConfig.schema();
        String qualifiedName = schema + ".\"" + tableName + "\"";

        try (var conn = dataSourceProvider.getConnection()) {
            dataSourceProvider.ensureSchemaExists(conn);

            // Enforce the 1-file-per-user limit
            int existingTables = countUserTables(conn, userUuid);
            if (existingTables >= sandboxConfig.maxTablesPerUser()) {
                throw ApiException.builder()
                        .code("SANDBOX_MAX_TABLES_REACHED")
                        .message("Maximum number of files per user reached (%d). Delete your existing data first."
                                .formatted(sandboxConfig.maxTablesPerUser()))
                        .status(Response.Status.CONFLICT)
                        .build();
            }

            // Delegate parsing to the appropriate parser
            ParsedFileData parsed = isExcel(extension)
                    ? excelParser.parse(inputStream)
                    : parseCsv(inputStream, fileName);

            // Enforce the column limit — drop excess columns from both headers and every data row
            if (parsed.headers().size() > MAX_COLUMNS) {
                log.warnf("File '%s' has %d columns — only the first %d will be loaded; the rest are discarded.",
                        fileName, parsed.headers().size(), MAX_COLUMNS);
                var trimmedHeaders = parsed.headers().subList(0, MAX_COLUMNS);
                var trimmedRows = parsed.rows().stream()
                        .map(row -> row.length <= MAX_COLUMNS ? row : java.util.Arrays.copyOf(row, MAX_COLUMNS))
                        .toList();
                parsed = new ParsedFileData(trimmedHeaders, trimmedRows);
            }

            if (parsed.headers().isEmpty()) {
                throw ApiException.builder()
                        .code("SANDBOX_EMPTY_FILE")
                        .message("The uploaded file has no column headers")
                        .status(Response.Status.BAD_REQUEST)
                        .build();
            }
            if (parsed.rows().isEmpty()) {
                throw ApiException.builder()
                        .code("SANDBOX_NO_DATA")
                        .message("The uploaded file contains headers but no data rows")
                        .status(Response.Status.BAD_REQUEST)
                        .build();
            }

            // Sanitize column names (safe for PostgreSQL identifiers), truncate to stay within
            // PostgreSQL's 63-char identifier limit, then deduplicate
            var sanitizedHeaders = deduplicateNames(
                    parsed.headers().stream()
                            .map(SandboxCsvService::sanitizeName)
                            .map(n -> n.length() > MAX_COL_NAME_LEN ? n.substring(0, MAX_COL_NAME_LEN) : n)
                            .toList()
            );

            // Infer PostgreSQL types from the actual data
            var columnTypes = columnProfiler.inferStructuralTypes(sanitizedHeaders, parsed.rows());

            // DDL + DML
            createTable(conn, qualifiedName, sanitizedHeaders, columnTypes);
            grantSparkReadAccess(conn, qualifiedName);
            long rowCount = insertData(conn, qualifiedName, sanitizedHeaders, columnTypes, parsed.rows());

            log.infof("Sandbox table created: %s  columns=%d  types=%s  rows=%d  user=%s",
                    qualifiedName, sanitizedHeaders.size(), columnTypes, rowCount, userUuid);

            return new CsvUploadResult(tableName, sanitizedHeaders, rowCount);

        } catch (ApiException e) {
            throw e;
        } catch (Exception e) {
            log.errorf(e, "Failed to process file upload for user %s", userUuid);
            throw ApiException.builder()
                    .code("SANDBOX_FILE_PROCESSING_ERROR")
                    .message("Failed to process file: " + e.getMessage())
                    .status(Response.Status.INTERNAL_SERVER_ERROR)
                    .build();
        }
    }

    // ── CSV parsing ──────────────────────────────────────────────────────────

    /**
     * Parse a CSV file into {@link ParsedFileData}.
     *
     * <p>The delimiter is <strong>auto-detected</strong> by examining the first line of the file
     * and choosing whichever candidate character ({@code , \t ; |}) produces the most fields.
     * This prevents the common failure where a tab- or semicolon-separated file is parsed with
     * comma as delimiter, resulting in every row being treated as a single column.
     *
     * <p>The header row is parsed manually (not via commons-csv's built-in
     * {@code setHeader()} / {@code setSkipHeaderRecord} combo) so that:
     * <ul>
     *   <li>Trailing empty columns (extra delimiters at the end of the header line) are silently
     *       discarded instead of throwing {@link IllegalArgumentException}.</li>
     *   <li>Empty column names in the middle of the header are replaced with {@code col_N}.</li>
     * </ul>
     */
    private ParsedFileData parseCsv(InputStream inputStream, String fileName) throws Exception {
        var reader = new InputStreamReader(inputStream, StandardCharsets.UTF_8);
        var bufferedReader = new BufferedReader(reader);

        // Read the first line to detect the delimiter, then reset to the beginning
        bufferedReader.mark(65536); // 64 KB look-ahead — enough for any reasonable header line
        String firstLine = bufferedReader.readLine();
        if (firstLine == null || firstLine.isBlank()) {
            throw ApiException.builder()
                    .code("SANDBOX_EMPTY_CSV")
                    .message("CSV file is empty or has no header row")
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }
        char delimiter = detectDelimiter(firstLine, fileName);
        bufferedReader.reset(); // rewind to position 0 so the parser re-reads the header

        log.infof("CSV '%s' — detected delimiter: %s", fileName, delimiterName(delimiter));

        // Parse without automatic header handling so we can sanitize empty/trailing header names
        CSVFormat format = CSVFormat.DEFAULT.builder()
                .setDelimiter(delimiter)
                .setTrim(true)
                .setIgnoreEmptyLines(true)
                .build();

        try (CSVParser parser = new CSVParser(bufferedReader, format)) {
            var recordIterator = parser.iterator();

            // ── First record = header row ─────────────────────────────────────
            if (!recordIterator.hasNext()) {
                throw ApiException.builder()
                        .code("SANDBOX_EMPTY_CSV")
                        .message("CSV file has no column headers")
                        .status(Response.Status.BAD_REQUEST)
                        .build();
            }
            CSVRecord headerRecord = recordIterator.next();

            // Collect raw header values
            var rawHeaders = new ArrayList<String>(headerRecord.size());
            for (int i = 0; i < headerRecord.size(); i++) {
                rawHeaders.add(headerRecord.get(i));
            }

            // Remove trailing empty/blank header cells (common with "data;;" exports)
            while (!rawHeaders.isEmpty() && rawHeaders.getLast().isBlank()) {
                rawHeaders.removeLast();
            }

            // Replace any remaining blank headers in the middle with auto-generated names
            for (int i = 0; i < rawHeaders.size(); i++) {
                if (rawHeaders.get(i).isBlank()) {
                    rawHeaders.set(i, "col_" + (i + 1));
                }
            }

            var headers = rawHeaders;
            if (headers.isEmpty()) {                throw ApiException.builder()
                        .code("SANDBOX_EMPTY_CSV")
                        .message("CSV file has no column headers")
                        .status(Response.Status.BAD_REQUEST)
                        .build();
            }

            // ── Remaining records = data rows ─────────────────────────────────
            var rows = new ArrayList<String[]>();
            while (recordIterator.hasNext()) {
                CSVRecord csvRecord = recordIterator.next();
                var row = new String[headers.size()];
                for (int i = 0; i < headers.size(); i++) {
                    String value = i < csvRecord.size() ? csvRecord.get(i) : null;
                    if (value != null && value.isBlank()) value = null;
                    row[i] = value;
                }
                rows.add(row);
            }
            return new ParsedFileData(headers, rows);
        }
    }

    /**
     * Detect the most likely delimiter by counting occurrences of each candidate in the first
     * data line. The candidate with the highest count wins. Falls back to comma if all counts are 0.
     *
     * <p>Note: This heuristic works correctly for well-formed files. It can misfire if a field
     * value contains more commas than the actual delimiter — but such files are rare in practice
     * and would be malformed anyway.
     */
    static char detectDelimiter(String firstLine, String fileName) {
        char best = ',';
        int maxCount = 0;
        for (char c : DELIMITER_CANDIDATES) {
            int count = countChar(firstLine, c);
            if (count > maxCount) {
                maxCount = count;
                best = c;
            }
        }
        if (maxCount == 0) {
            log.warnf("Could not detect a delimiter in '%s' — defaulting to comma", fileName);
        }
        return best;
    }

    private static int countChar(String s, char c) {
        int count = 0;
        for (int i = 0; i < s.length(); i++) {
            if (s.charAt(i) == c) count++;
        }
        return count;
    }

    private static String delimiterName(char c) {
        return switch (c) {
            case ',' -> "comma (,)";
            case '\t' -> "tab (\\t)";
            case ';' -> "semicolon (;)";
            case '|' -> "pipe (|)";
            default -> String.valueOf(c);
        };
    }

    // ── File-type helpers ────────────────────────────────────────────────────

    private static String getExtension(String fileName) {
        int dot = fileName.lastIndexOf('.');
        return (dot >= 0 && dot < fileName.length() - 1)
                ? fileName.substring(dot + 1).toLowerCase()
                : "";
    }

    private static boolean isExcel(String extension) {
        return extension.equals("xlsx") || extension.equals("xls");
    }

    // ── Column info ──────────────────────────────────────────────────────────

    /**
     * Get columns of a sandbox table with their PostgreSQL types.
     */
    public List<ColumnInfo> getTableColumns(String tableName) {
        String schema = sandboxConfig.schema();
        try (var conn = dataSourceProvider.getConnection()) {
            dataSourceProvider.ensureSchemaExists(conn);
            var columns = new ArrayList<ColumnInfo>();
            try (var stmt = conn.prepareStatement("""
                    SELECT a.attname as column_name,
                           pg_catalog.format_type(a.atttypid, a.atttypmod) as data_type
                    FROM pg_catalog.pg_attribute a
                    JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
                    JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = ?
                    AND c.relname = ?
                    AND a.attnum > 0
                    AND NOT a.attisdropped
                    ORDER BY a.attnum
                    """)) {
                stmt.setString(1, schema);
                stmt.setString(2, tableName);
                var rs = stmt.executeQuery();
                while (rs.next()) {
                    columns.add(new ColumnInfo(rs.getString("column_name"), rs.getString("data_type")));
                }
            }
            return columns;
        } catch (SQLException e) {
            log.errorf(e, "Failed to get columns for sandbox table %s", tableName);
            throw new RuntimeException("Failed to get table columns", e);
        }
    }

    public record ColumnInfo(String name, String type) {}

    // ── Table management ─────────────────────────────────────────────────────

    /**
     * List all table names belonging to a sandbox user (identified by UUID suffix).
     */
    public List<String> getUserTables(String userUuid) {
        String schema = sandboxConfig.schema();
        try (var conn = dataSourceProvider.getConnection()) {
            dataSourceProvider.ensureSchemaExists(conn);
            return listUserTables(conn, schema, userUuid);
        } catch (SQLException e) {
            log.warnf(e, "Failed to list tables for sandbox user %s — returning empty list", userUuid);
            return List.of();
        }
    }

    /**
     * Delete ALL tables belonging to a sandbox user.
     */
    public int deleteUserData(String userUuid) {
        String schema = sandboxConfig.schema();
        try (var conn = dataSourceProvider.getConnection()) {
            dataSourceProvider.ensureSchemaExists(conn);
            var tables = listUserTables(conn, schema, userUuid);
            for (String table : tables) {
                dropTable(conn, schema, table);
            }
            log.infof("Deleted %d sandbox tables for user %s", tables.size(), userUuid);
            return tables.size();
        } catch (SQLException e) {
            log.warnf(e, "Failed to delete tables for sandbox user %s — returning 0", userUuid);
            return 0;
        }
    }

    // ── Static naming helpers ────────────────────────────────────────────────

    static String sanitizeName(String name) {
        String sanitized = SAFE_NAME_PATTERN.matcher(name.trim()).replaceAll("_").toLowerCase();
        sanitized = sanitized.replaceAll("_+", "_").replaceAll("^_|_$", "");
        if (sanitized.isEmpty()) {
            sanitized = "col";
        }
        return sanitized;
    }

    /**
     * Ensures every name in the list is unique.
     * <p>
     * The first occurrence of a name keeps it as-is. Each subsequent occurrence that would
     * produce a collision gets a numeric suffix {@code _1}, {@code _2}, … skipping any value
     * that is already taken by another column (either as an original name or a previously
     * generated suffix).
     * <p>
     * Example: {@code ["name", "name_1", "name", "name"]} →
     * {@code ["name", "name_1", "name_2", "name_3"]}
     * (note: {@code name_1} is already taken so the first duplicate jumps straight to {@code name_2}).
     */
    static List<String> deduplicateNames(List<String> names) {
        // usedNames tracks every final name placed in the output — the authoritative collision set
        var usedNames = new java.util.HashSet<String>(names.size() * 2);
        var result = new ArrayList<String>(names.size());

        for (String name : names) {
            if (usedNames.add(name)) {
                // Name was not yet taken — use it directly
                result.add(name);
            } else {
                // Collision — find the next free suffixed variant
                int suffix = 1;
                String candidate;
                do {
                    candidate = name + "_" + suffix++;
                } while (!usedNames.add(candidate));
                result.add(candidate);
            }
        }
        return result;
    }

    static String buildTableName(String fileName, String userUuid) {
        String baseName = fileName;
        int dotIdx = baseName.lastIndexOf('.');
        if (dotIdx > 0) {
            baseName = baseName.substring(0, dotIdx);
        }
        String sanitized = sanitizeName(baseName);
        String uuidPart = userUuid.replace("-", "");
        int maxBaseLen = 63 - uuidPart.length() - 1;
        if (sanitized.length() > maxBaseLen) {
            sanitized = sanitized.substring(0, maxBaseLen);
        }
        return sanitized + "_" + uuidPart;
    }

    // ── DDL & DML ────────────────────────────────────────────────────────────

    private void createTable(Connection conn, String qualifiedName, List<String> columns, List<String> types) throws SQLException {
        var sb = new StringBuilder("CREATE TABLE ");
        sb.append(qualifiedName).append(" (");
        for (int i = 0; i < columns.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append("\"").append(columns.get(i)).append("\" ").append(types.get(i));
        }
        sb.append(")");
        try (var stmt = conn.createStatement()) {
            stmt.execute(sb.toString());
        }
    }

    private long insertData(Connection conn, String qualifiedName,
                            List<String> columns, List<String> columnTypes,
                            List<String[]> rows) throws SQLException {
        if (columns.isEmpty() || rows.isEmpty()) return 0;

        var sb = new StringBuilder("INSERT INTO ");
        sb.append(qualifiedName).append(" (");
        for (int i = 0; i < columns.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append("\"").append(columns.get(i)).append("\"");
        }
        sb.append(") VALUES (");
        for (int i = 0; i < columns.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append("?");
        }
        sb.append(")");

        long rowCount = 0;
        conn.setAutoCommit(false);
        try (var pstmt = conn.prepareStatement(sb.toString())) {
            for (String[] row : rows) {
                for (int i = 0; i < columns.size(); i++) {
                    String value = i < row.length ? row[i] : null;
                    setTypedParameter(pstmt, i + 1, value, columnTypes.get(i));
                }
                pstmt.addBatch();
                rowCount++;

                if (rowCount % BATCH_SIZE == 0) {
                    pstmt.executeBatch();
                }
            }
            pstmt.executeBatch();
            conn.commit();
        } catch (SQLException e) {
            conn.rollback();
            throw e;
        } finally {
            conn.setAutoCommit(true);
        }
        return rowCount;
    }

    /**
     * Set a PreparedStatement parameter using the correct JDBC type for the inferred PostgreSQL column type.
     * Falls back to setString if parsing fails (e.g., mixed or unexpected data in that cell).
     */
    private void setTypedParameter(PreparedStatement pstmt, int idx, String value, String pgType) throws SQLException {
        if (value == null) {
            pstmt.setNull(idx, pgTypeToSqlType(pgType));
            return;
        }
        try {
            switch (pgType) {
                case "BOOLEAN"          -> pstmt.setBoolean(idx, parseBoolean(value));
                case "SMALLINT"         -> pstmt.setShort(idx, Short.parseShort(value));
                case "INTEGER"          -> pstmt.setInt(idx, Integer.parseInt(value));
                case "BIGINT"           -> pstmt.setLong(idx, Long.parseLong(value));
                case "DOUBLE PRECISION" -> pstmt.setDouble(idx, Double.parseDouble(value));
                case "DATE"             -> pstmt.setDate(idx, parseSqlDate(value));
                default                 -> pstmt.setString(idx, value);
            }
        } catch (Exception e) {
            log.warnf("Type mismatch pgType=%s value='%s', falling back to TEXT: %s", pgType, value, e.getMessage());
            pstmt.setString(idx, value);
        }
    }

    private int pgTypeToSqlType(String pgType) {
        return switch (pgType) {
            case "BOOLEAN"          -> Types.BOOLEAN;
            case "SMALLINT"         -> Types.SMALLINT;
            case "INTEGER"          -> Types.INTEGER;
            case "BIGINT"           -> Types.BIGINT;
            case "DOUBLE PRECISION" -> Types.DOUBLE;
            case "DATE"             -> Types.DATE;
            default                 -> Types.VARCHAR;
        };
    }

    private boolean parseBoolean(String v) {
        return switch (v.toLowerCase()) {
            case "true", "yes", "y", "1" -> true;
            default -> false;
        };
    }

    private Date parseSqlDate(String v) {
        for (var fmt : DATE_FORMATS) {
            try { return Date.valueOf(LocalDate.parse(v, fmt)); }
            catch (DateTimeParseException ignored) { }
        }
        throw new IllegalArgumentException("Cannot parse date value: " + v);
    }

    // ── Table listing / dropping ─────────────────────────────────────────────

    private int countUserTables(Connection conn, String userUuid) throws SQLException {
        String schema = sandboxConfig.schema();
        String suffix = "%" + userUuid.replace("-", "");
        try (var stmt = conn.prepareStatement("""
                SELECT COUNT(*)
                FROM pg_tables
                WHERE schemaname = ?
                AND tablename LIKE ?
                """)) {
            stmt.setString(1, schema);
            stmt.setString(2, suffix);
            var rs = stmt.executeQuery();
            rs.next();
            return rs.getInt(1);
        }
    }

    private List<String> listUserTables(Connection conn, String schema, String userUuid) throws SQLException {
        String suffix = "%" + userUuid.replace("-", "");
        var tables = new ArrayList<String>();
        try (var stmt = conn.prepareStatement("""
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = ?
                AND tablename LIKE ?
                """)) {
            stmt.setString(1, schema);
            stmt.setString(2, suffix);
            var rs = stmt.executeQuery();
            while (rs.next()) {
                tables.add(rs.getString("tablename"));
            }
        }
        return tables;
    }

    private void dropTable(Connection conn, String schema, String tableName) throws SQLException {
        String qualifiedName = schema + ".\"" + tableName + "\"";
        try (var stmt = conn.createStatement()) {
            stmt.execute("DROP TABLE IF EXISTS " + qualifiedName);
        }
    }

    /**
     * Grant SELECT on a newly created table to the Spark IAM service account.
     * This is needed because the API service account owns the table, but the
     * Spark profiling/diagnosis jobs run under a different IAM identity and need
     * to read the uploaded data.
     *
     * <p>Uses the Spark DB IAM user from {@link com.procibernetica.blooquality.config.JobsConfig#dbIamUser()}.
     * The GRANT is best-effort — if it fails (e.g. in local dev with plain postgres auth)
     * the upload still succeeds; the DBA can fix permissions manually.</p>
     */
    private void grantSparkReadAccess(Connection conn, String qualifiedName) {
        String sparkUser = jobsConfig.dbIamUser();
        if (sparkUser == null || sparkUser.isBlank()) {
            return;
        }
        try (var stmt = conn.createStatement()) {
            stmt.execute("GRANT SELECT ON " + qualifiedName + " TO \"" + sparkUser + "\"");
            log.infof("Granted SELECT on %s to Spark user %s", qualifiedName, sparkUser);
        } catch (SQLException e) {
            // Best-effort: don't fail the upload if GRANT fails (e.g. local dev, role doesn't exist)
            log.warnf(e, "Failed to grant SELECT on %s to Spark user %s — Spark job may fail to read this table",
                    qualifiedName, sparkUser);
        }
    }
}

