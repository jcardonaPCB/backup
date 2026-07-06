package com.procibernetica.blooquality.sandbox.entity;
import java.io.Serializable;
import java.util.Objects;
public class ProfilingCorrelationResultId implements Serializable {
    public String runId;
    public String columnA;
    public String columnB;
    public ProfilingCorrelationResultId() {}
    public ProfilingCorrelationResultId(String runId, String columnA, String columnB) {
        this.runId = runId;
        this.columnA = columnA;
        this.columnB = columnB;
    }
    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof ProfilingCorrelationResultId)) return false;
        ProfilingCorrelationResultId that = (ProfilingCorrelationResultId) o;
        return Objects.equals(runId, that.runId)
                && Objects.equals(columnA, that.columnA)
                && Objects.equals(columnB, that.columnB);
    }
    @Override
    public int hashCode() {
        return Objects.hash(runId, columnA, columnB);
    }
}
