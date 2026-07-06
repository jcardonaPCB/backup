package com.procibernetica.blooquality.sandbox.dto.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

/**
 * Represents a single chart in the profiling results response.
 * The frontend consumes an array of these to render dashboard charts.
 *
 * <ul>
 *   <li><b>chartName</b>: Display name in Spanish (e.g., "Calidad general de datos")</li>
 *   <li><b>chartType</b>: A {@link ChartType} enum value serialized as a lowercase string</li>
 *   <li><b>data</b>: Chart-specific payload — shape depends on chartType:
 *       <ul>
 *         <li>gauge   → {@code { "value": 17.1 }}  (0–100 quality score)</li>
 *         <li>numeric → {@code { "value": 85.5 }}</li>
 *         <li>bar     → {@code [{ "column_name": "x", "null_count": 10 }, ...]}</li>
 *         <li>spider  → {@code { "dama_uniqueness": 0.95, "dama_validity": 0.99, ... }}</li>
 *         <li>pie     → {@code [{ "data_type": "text", "count": 5 }, ...]}</li>
 *         <li>table   → {@code [{ "column_name": "x", "data_type": "text", ... }, ...]}</li>
 *       </ul>
 *   </li>
 * </ul>
 */
@Builder
@AllArgsConstructor
@NoArgsConstructor
public class ProfilingChartResponse {
    public String chartName;
    public ChartType chartType;
    public Object data;
}

