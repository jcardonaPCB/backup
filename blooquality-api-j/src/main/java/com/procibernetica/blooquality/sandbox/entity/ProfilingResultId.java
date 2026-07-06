package com.procibernetica.blooquality.sandbox.entity;

import lombok.AllArgsConstructor;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;

import java.io.Serializable;
import java.util.UUID;

/**
 * Composite primary key for {@code ProfilingResult}.
 * A profiling result row is uniquely identified by the combination of the
 * run it belongs to ({@code runId}) and the column it describes ({@code columnName}).
 */
@NoArgsConstructor
@AllArgsConstructor
@EqualsAndHashCode
public class ProfilingResultId implements Serializable {
    public UUID runId;
    public String columnName;
}


