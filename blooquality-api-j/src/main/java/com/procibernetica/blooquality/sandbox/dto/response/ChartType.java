package com.procibernetica.blooquality.sandbox.dto.response;

import com.fasterxml.jackson.annotation.JsonValue;

/**
 * Supported chart types for profiling result charts.
 * The frontend uses this value to select the correct chart rendering component.
 *
 * <ul>
 *   <li>{@link #GAUGE}   — semicircular gauge (0–100%), e.g. overall data quality score</li>
 *   <li>{@link #NUMERIC} — single large number, e.g. total rows, total nulls</li>
 *   <li>{@link #BAR}     — horizontal / vertical bar chart, e.g. top 10 nulls per column</li>
 *   <li>{@link #PIE}     — pie / donut chart, e.g. data type distribution</li>
 *   <li>{@link #SPIDER}  — radar / spider chart, e.g. DAMA dimension averages</li>
 *   <li>{@link #TABLE}   — data table, e.g. per-column summary</li>
 *   <li>{@link #LINEAR} — line chart, e.g. time-series trends per dimension</li>
 * </ul>
 */
public enum ChartType {
    GAUGE("gauge"),
    NUMERIC("numeric"),
    BAR("bar"),
    PIE("pie"),
    SPIDER("spider"),
    TABLE("table"),
    LINEAR("linear");

    private final String value;

    ChartType(String value) {
        this.value = value;
    }

    /**
     * Serialized as the lowercase string value in JSON (e.g. "gauge", "numeric").
     */
    @JsonValue
    public String getValue() {
        return value;
    }
}

