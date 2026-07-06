package com.procibernetica.blooquality.sandbox.service;

import java.util.List;

/**
 * Holds the result of parsing a tabular file (CSV or Excel).
 * Used as the common intermediate representation before table creation.
 *
 * @param headers raw column names extracted from the first row / header row
 * @param rows    each element is a String array of length == headers.size();
 *                null values represent empty/blank cells
 */
public record ParsedFileData(List<String> headers, List<String[]> rows) {}

