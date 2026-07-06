package com.procibernetica.blooquality.sandbox.service;

import com.google.i18n.phonenumbers.PhoneNumberUtil;
import com.procibernetica.blooquality.sandbox.dto.ColumnMetadata;
import com.procibernetica.blooquality.sandbox.dto.ColumnMetadata.TopValue;
import jakarta.enterprise.context.ApplicationScoped;
import org.apache.commons.validator.routines.EmailValidator;
import org.apache.commons.validator.routines.UrlValidator;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.stream.Stream;

@ApplicationScoped
public class ColumnProfiler {

    private static final int SEMANTIC_SAMPLE_LIMIT = 50;
    private static final int TOP_VALUES_LIMIT = 5;

    private static final Set<String> BOOLEAN_FLAG_VALUES =
            Set.of("true", "false", "yes", "no", "y", "n", "1", "0");

    private static final Set<String> ISO_COUNTRIES =
            Set.of(Locale.getISOCountries());

    private static final Set<String> ISO_CURRENCIES =
            Currency.getAvailableCurrencies().stream()
                    .flatMap(c -> Stream.of(c.getCurrencyCode(), c.getSymbol()))
                    .collect(Collectors.toUnmodifiableSet());

    private static final Pattern IP_V4 = Pattern.compile(
            "^((25[0-5]|2[0-4]\\d|[01]?\\d\\d?)\\.){3}(25[0-5]|2[0-4]\\d|[01]?\\d\\d?)$");
    private static final Pattern IP_V6 = Pattern.compile(
            "^([0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}$");
    private static final Pattern IBAN = Pattern.compile(
            "^[A-Z]{2}\\d{2}[A-Z0-9]{4,}$");
    private static final Pattern DIGIT_RUN = Pattern.compile("\\d+");
    private static final Pattern ALPHA_RUN = Pattern.compile("[a-zA-Z]+");

    private static final PhoneNumberUtil PHONE_UTIL = PhoneNumberUtil.getInstance();
    private static final EmailValidator EMAIL_VALIDATOR = EmailValidator.getInstance();
    private static final UrlValidator URL_VALIDATOR = new UrlValidator(
            new String[]{"http", "https", "ftp"}, UrlValidator.ALLOW_LOCAL_URLS);

    private static final DateTimeFormatter[] DATE_FORMATS = {
            DateTimeFormatter.ISO_LOCAL_DATE,           // yyyy-MM-dd
            DateTimeFormatter.ofPattern("dd/MM/yyyy"),
            DateTimeFormatter.ofPattern("yyyy/MM/dd"),
            DateTimeFormatter.ofPattern("dd-MM-yyyy"),
    };

    // ---- Structural type inference ------------------------------------------

    /**
     * Infer the PostgreSQL structural data type for each column by examining ALL non-null values.
     * Check order (most specific → least specific):
     * BOOLEAN → SMALLINT → INTEGER → BIGINT → DOUBLE PRECISION → DATE → TEXT (default).
     *
     * @param columns sanitized column names
     * @param rows    all buffered data rows
     * @return list of PostgreSQL DDL type names, one per column, same order as columns
     */
    public List<String> inferStructuralTypes(List<String> columns, List<String[]> rows) {
        var types = new ArrayList<String>(columns.size());
        for (int c = 0; c < columns.size(); c++) {
            types.add(inferColumnType(c, rows));
        }
        return types;
    }

    private String inferColumnType(int colIndex, List<String[]> rows) {
        var nonNullValues = rows.stream()
                .map(row -> colIndex < row.length ? row[colIndex] : null)
                .filter(v -> v != null && !v.isBlank())
                .map(String::trim)
                .toList();

        if (nonNullValues.isEmpty()) return "TEXT";

        if (allMatch(nonNullValues, v -> BOOLEAN_FLAG_VALUES.contains(v.toLowerCase()))) return "BOOLEAN";
        if (allMatch(nonNullValues, this::isSmallIntValue))  return "SMALLINT";
        if (allMatch(nonNullValues, this::isIntegerValue))   return "INTEGER";
        if (allMatch(nonNullValues, this::isBigIntValue))    return "BIGINT";
        if (allMatch(nonNullValues, this::isDoubleValue))    return "DOUBLE PRECISION";
        if (allMatch(nonNullValues, this::isDateValue))      return "DATE";

        return "TEXT";
    }

    private boolean isSmallIntValue(String v) {
        try { Short.parseShort(v); return true; }
        catch (NumberFormatException e) { return false; }
    }

    private boolean isIntegerValue(String v) {
        try { Integer.parseInt(v); return true; }
        catch (NumberFormatException e) { return false; }
    }

    private boolean isBigIntValue(String v) {
        try { Long.parseLong(v); return true; }
        catch (NumberFormatException e) { return false; }
    }

    private boolean isDoubleValue(String v) {
        try {
            Double.parseDouble(v);
            return !v.equalsIgnoreCase("NaN") && !v.equalsIgnoreCase("Infinity")
                    && !v.equalsIgnoreCase("-Infinity");
        } catch (NumberFormatException e) { return false; }
    }

    private boolean isDateValue(String v) {
        for (var fmt : DATE_FORMATS) {
            try { LocalDate.parse(v, fmt); return true; }
            catch (DateTimeParseException ignored) { }
        }
        return false;
    }

    // ---- Semantic profiling -------------------------------------------------

    /**
     * Profile all columns. Returns one ColumnMetadata per column in the same order.
     *
     * @param columns     sanitized column names
     * @param types       inferred structural type names (pgDdlName strings, e.g. "integer", "text")
     * @param rows        all buffered data rows
     */
    public List<ColumnMetadata> profile(List<String> columns, List<String> types, List<String[]> rows) {
        var result = new ArrayList<ColumnMetadata>(columns.size());
        for (int c = 0; c < columns.size(); c++) {
            result.add(profileColumn(c, types.get(c), rows));
        }
        return result;
    }

    private ColumnMetadata profileColumn(int colIndex, String structuralType, List<String[]> rows) {
        int total = rows.size();

        var allValues = new ArrayList<String>(total);
        int nullCount = 0;
        for (String[] row : rows) {
            String v = colIndex < row.length ? row[colIndex] : null;
            if (v == null || v.isBlank()) {
                nullCount++;
                allValues.add(null);
            } else {
                allValues.add(v.trim());
            }
        }

        double nullRate = total == 0 ? 0.0 : (double) nullCount / total;

        var nonNullValues = allValues.stream()
                .filter(Objects::nonNull)
                .toList();

        if (nonNullValues.isEmpty()) {
            return new ColumnMetadata("UNKNOWN", nullRate, 0.0,
                    List.of(), List.of(), null, null, null, null);
        }

        // Cardinality
        long distinctCount = nonNullValues.stream().distinct().count();
        double cardinality = (double) distinctCount / nonNullValues.size();

        // Top values by frequency
        var freq = new HashMap<String, Long>();
        for (String v : nonNullValues) {
            freq.merge(v, 1L, Long::sum);
        }
        var topValues = freq.entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
                .limit(TOP_VALUES_LIMIT)
                .map(e -> new TopValue(e.getKey(), e.getValue()))
                .toList();

        // Representative samples: first, middle, last
        var samples = pickSamples(nonNullValues);

        // Min / max (lexicographic)
        String minValue = nonNullValues.stream().min(Comparator.naturalOrder()).orElse(null);
        String maxValue = nonNullValues.stream().max(Comparator.naturalOrder()).orElse(null);

        // Average length
        double avgLength = nonNullValues.stream()
                .mapToInt(String::length)
                .average()
                .orElse(0.0);

        // Pattern fingerprint from first sample
        String patternSample = samples.isEmpty() ? null : fingerprint(samples.get(0));

        // Semantic type
        String semanticType = detectSemanticType(nonNullValues, cardinality, avgLength, structuralType);

        return new ColumnMetadata(semanticType, nullRate, cardinality,
                samples, topValues, patternSample, minValue, maxValue, avgLength);
    }

    private List<String> pickSamples(List<String> nonNullValues) {
        int size = nonNullValues.size();
        var seen = new LinkedHashSet<String>();
        seen.add(nonNullValues.get(0));
        if (size > 1) seen.add(nonNullValues.get(size / 2));
        if (size > 2) seen.add(nonNullValues.get(size - 1));
        return List.copyOf(seen);
    }

    private String detectSemanticType(List<String> nonNullValues, double cardinality,
                                      double avgLength, String structuralType) {
        List<String> sample;
        if (cardinality < 0.1) {
            sample = nonNullValues.stream().distinct().limit(5).toList();
        } else {
            sample = nonNullValues.size() > SEMANTIC_SAMPLE_LIMIT
                    ? nonNullValues.subList(0, SEMANTIC_SAMPLE_LIMIT)
                    : nonNullValues;
        }

        if (allMatch(sample, this::isUuid))         return "UUID";
        if (allMatch(sample, this::isEmail))        return "EMAIL";
        if (allMatch(sample, this::isPhone))        return "PHONE";
        if (allMatch(sample, this::isUrl))          return "URL";
        if (allMatch(sample, this::isIp))           return "IP";
        if (allMatch(sample, this::isIban))         return "IBAN";
        if (allMatch(sample, this::isIsoCountry))   return "ISO_COUNTRY";
        if (allMatch(sample, this::isIsoCurrency))  return "ISO_CURRENCY";
        if (isBooleanFlag(structuralType, sample))  return "BOOLEAN_FLAG";
        if (cardinality > 0.95 && avgLength < 50
                && allMatch(sample, v -> !v.contains(" "))) return "IDENTIFIER";
        if (avgLength > 50 || mostHaveSpaces(sample)) return "FREE_TEXT";

        return "UNKNOWN";
    }

    // ---- Semantic checkers ----

    private boolean isUuid(String v) {
        try { UUID.fromString(v); return true; } catch (IllegalArgumentException e) { return false; }
    }

    private boolean isEmail(String v) {
        return EMAIL_VALIDATOR.isValid(v);
    }

    private boolean isPhone(String v) {
        try {
            return PHONE_UTIL.isPossibleNumber(PHONE_UTIL.parse(v, null));
        } catch (Exception e) {
            return false;
        }
    }

    private boolean isUrl(String v) {
        return URL_VALIDATOR.isValid(v);
    }

    private boolean isIp(String v) {
        return IP_V4.matcher(v).matches() || IP_V6.matcher(v).matches();
    }

    private boolean isIban(String v) {
        return IBAN.matcher(v.replaceAll("\\s", "")).matches();
    }

    private boolean isIsoCountry(String v) {
        return ISO_COUNTRIES.contains(v.toUpperCase());
    }

    private boolean isIsoCurrency(String v) {
        return ISO_CURRENCIES.contains(v.toUpperCase()) || ISO_CURRENCIES.contains(v);
    }

    private boolean isBooleanFlag(String structuralType, List<String> sample) {
        if ("boolean".equals(structuralType)) return true;
        return allMatch(sample, v -> BOOLEAN_FLAG_VALUES.contains(v.toLowerCase()));
    }

    private boolean mostHaveSpaces(List<String> sample) {
        long withSpaces = sample.stream().filter(v -> v.contains(" ")).count();
        return withSpaces > sample.size() / 2;
    }

    private boolean allMatch(List<String> values, java.util.function.Predicate<String> predicate) {
        if (values.isEmpty()) return false;
        return values.stream().allMatch(predicate);
    }

    /**
     * Produces a regex-style structural fingerprint from a single value.
     * Example: "2024-01-15" → "\d+-\d+-\d+"
     * Example: "ABC-001"   → "[a-z]+-\d+"
     */
    static String fingerprint(String value) {
        if (value == null || value.isBlank()) return null;
        String s = value.toLowerCase();
        s = DIGIT_RUN.matcher(s).replaceAll("\\\\d+");
        s = ALPHA_RUN.matcher(s).replaceAll("[a-z]+");
        s = s.replaceAll("(\\\\d\\+)\\1+", "$1");
        s = s.replaceAll("(\\[a-z\\]\\+)\\1+", "$1");
        return s;
    }
}