package com.procibernetica.blooquality.sandbox.service;

import jakarta.enterprise.context.ApplicationScoped;
import lombok.extern.jbosslog.JBossLog;
import org.apache.poi.ss.usermodel.*;

import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

/**
 * Parses Excel files (.xlsx and .xls) into a {@link ParsedFileData} object.
 *
 * <p>Rules applied during parsing:
 * <ul>
 *   <li>Only the <strong>first sheet</strong> is read; all other sheets are ignored.</li>
 *   <li>Charts and drawing objects are ignored automatically (POI does not expose them as cell data).</li>
 *   <li>Formulas are <strong>evaluated</strong> to their computed value using {@link FormulaEvaluator}.</li>
 *   <li>Merged cells: only the top-left cell contains a value; the rest are treated as blank.</li>
 *   <li>Date-formatted numeric cells are converted to ISO-8601 date strings (yyyy-MM-dd).</li>
 *   <li>Integer-valued numeric cells (e.g. 42.0) are returned without a decimal point (e.g. "42").</li>
 *   <li>Completely empty rows are skipped.</li>
 *   <li>Trailing empty columns in the header row are not added to the column list.</li>
 * </ul>
 */
@ApplicationScoped
@JBossLog
public class SandboxExcelParser {

    /**
     * Parse the given Excel input stream and return the tabular data.
     *
     * @param inputStream raw bytes of an .xlsx or .xls file
     * @return parsed headers and rows
     * @throws IOException              if the stream cannot be read
     * @throws IllegalArgumentException if the sheet has no usable header row
     */
    public ParsedFileData parse(InputStream inputStream) throws IOException {
        try (Workbook workbook = WorkbookFactory.create(inputStream)) {

            int sheetCount = workbook.getNumberOfSheets();
            Sheet sheet = workbook.getSheetAt(0);
            if (sheetCount > 1) {
                log.infof("Excel file has %d sheets — only reading sheet '%s' (index 0); the remaining %d sheet(s) will be discarded.",
                        sheetCount, sheet.getSheetName(), sheetCount - 1);
            }
            log.debugf("Excel: reading sheet '%s' (%d rows)", sheet.getSheetName(), sheet.getLastRowNum() + 1);

            FormulaEvaluator evaluator = workbook.getCreationHelper().createFormulaEvaluator();
            // Lenient mode: if a formula fails (e.g. unsupported function) keep the raw cached value
            evaluator.setIgnoreMissingWorkbooks(true);

            // ── 1. Extract headers from the first non-empty row ──────────────
            int firstRowIdx = sheet.getFirstRowNum();
            Row headerRow = sheet.getRow(firstRowIdx);
            if (headerRow == null) {
                throw new IllegalArgumentException("Excel file has no data on the first sheet");
            }

            List<String> headers = extractHeaders(headerRow, evaluator);
            if (headers.isEmpty()) {
                throw new IllegalArgumentException("Excel file header row contains no readable column names");
            }

            // ── 2. Extract data rows ─────────────────────────────────────────
            List<String[]> rows = new ArrayList<>();
            for (int r = firstRowIdx + 1; r <= sheet.getLastRowNum(); r++) {
                Row row = sheet.getRow(r);
                if (row == null || isRowBlank(row)) {
                    continue;
                }
                String[] values = new String[headers.size()];
                for (int c = 0; c < headers.size(); c++) {
                    Cell cell = row.getCell(c, Row.MissingCellPolicy.RETURN_BLANK_AS_NULL);
                    String val = cellToString(cell, evaluator);
                    values[c] = (val != null && !val.isBlank()) ? val.trim() : null;
                }
                rows.add(values);
            }

            log.infof("Excel parsed: %d columns, %d data rows", headers.size(), rows.size());
            return new ParsedFileData(headers, rows);
        }
    }

    // ── Private helpers ──────────────────────────────────────────────────────

    /**
     * Read header row cells from left to right, stopping at the last non-blank cell.
     * Trailing blank cells are excluded so they don't generate phantom columns.
     */
    private List<String> extractHeaders(Row headerRow, FormulaEvaluator evaluator) {
        List<String> headers = new ArrayList<>();
        int lastCell = headerRow.getLastCellNum(); // exclusive upper bound

        for (int c = 0; c < lastCell; c++) {
            Cell cell = headerRow.getCell(c, Row.MissingCellPolicy.RETURN_BLANK_AS_NULL);
            String val = cellToString(cell, evaluator);
            headers.add((val != null && !val.isBlank()) ? val.trim() : "col_" + (c + 1));
        }

        // Remove trailing phantom "col_N" entries (blank header cells at the end)
        int end = headers.size();
        while (end > 0 && headers.get(end - 1).matches("col_\\d+")) {
            // Only remove if the original cell was blank (i.e. the name was auto-generated)
            Cell cell = headerRow.getCell(end - 1, Row.MissingCellPolicy.RETURN_BLANK_AS_NULL);
            String rawVal = cellToString(cell, evaluator);
            if (rawVal == null || rawVal.isBlank()) {
                end--;
            } else {
                break;
            }
        }
        return headers.subList(0, end);
    }

    /**
     * Convert a cell to its string representation.
     * Formulas are evaluated; dates use ISO-8601; integers drop the decimal point.
     * Returns {@code null} for blank or error cells.
     */
    private String cellToString(Cell cell, FormulaEvaluator evaluator) {
        if (cell == null) return null;

        CellType effectiveType = cell.getCellType();

        // Evaluate formula first
        if (effectiveType == CellType.FORMULA) {
            try {
                CellValue cv = evaluator.evaluate(cell);
                effectiveType = cv.getCellType();
                return switch (effectiveType) {
                    case NUMERIC -> formatNumericCell(cell, cv.getNumberValue());
                    case BOOLEAN -> String.valueOf(cv.getBooleanValue());
                    case STRING  -> cv.getStringValue();
                    default      -> null;
                };
            } catch (Exception e) {
                log.warnf("Formula evaluation failed for cell (%d,%d): %s — using cached value",
                        cell.getRowIndex(), cell.getColumnIndex(), e.getMessage());
                // Fall through and use the cached value below
                effectiveType = cell.getCachedFormulaResultType();
            }
        }

        return switch (effectiveType) {
            case NUMERIC  -> formatNumericCell(cell, cell.getNumericCellValue());
            case STRING   -> cell.getStringCellValue().trim();
            case BOOLEAN  -> String.valueOf(cell.getBooleanCellValue());
            case BLANK    -> null;
            default       -> null;
        };
    }

    /**
     * Format a numeric cell value: dates → ISO-8601, integers → no decimal, floats → as-is.
     */
    private String formatNumericCell(Cell cell, double value) {
        if (DateUtil.isCellDateFormatted(cell)) {
            try {
                return cell.getLocalDateTimeCellValue().toLocalDate().toString(); // yyyy-MM-dd
            } catch (Exception e) {
                return String.valueOf(value);
            }
        }
        // Drop the .0 for whole numbers (e.g. 42.0 → "42")
        if (value == Math.floor(value) && !Double.isInfinite(value) && Math.abs(value) < 1e15) {
            return String.valueOf((long) value);
        }
        return String.valueOf(value);
    }

    /**
     * Returns {@code true} if every cell in the row is blank.
     */
    private boolean isRowBlank(Row row) {
        for (Cell cell : row) {
            if (cell != null && cell.getCellType() != CellType.BLANK) {
                return false;
            }
        }
        return true;
    }
}


