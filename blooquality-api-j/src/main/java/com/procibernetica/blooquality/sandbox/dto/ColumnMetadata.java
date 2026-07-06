package com.procibernetica.blooquality.sandbox.dto;

import java.util.List;

/**
 * Statistical and semantic metadata computed for a single CSV column during upload.
 * Stored as JSONB on SourceField.metadata and used by profiling and rule recommendation.
 */
public class ColumnMetadata {

    private String semanticType;
    private double nullRate;
    private double cardinality;
    private List<String> samples;
    private List<TopValue> topValues;
    private String patternSample;
    private String minValue;
    private String maxValue;
    private Double avgLength;

    // ---- Constructors -------------------------------------------------------

    public ColumnMetadata() {}

    public ColumnMetadata(
            String semanticType,
            double nullRate,
            double cardinality,
            List<String> samples,
            List<TopValue> topValues,
            String patternSample,
            String minValue,
            String maxValue,
            Double avgLength
    ) {
        this.semanticType = semanticType;
        this.nullRate = nullRate;
        this.cardinality = cardinality;
        this.samples = samples;
        this.topValues = topValues;
        this.patternSample = patternSample;
        this.minValue = minValue;
        this.maxValue = maxValue;
        this.avgLength = avgLength;
    }

    // ---- Getters ------------------------------------------------------------

    public String getSemanticType()       { return semanticType; }
    public double getNullRate()           { return nullRate; }
    public double getCardinality()        { return cardinality; }
    public List<String> getSamples()      { return samples; }
    public List<TopValue> getTopValues()  { return topValues; }
    public String getPatternSample()      { return patternSample; }
    public String getMinValue()           { return minValue; }
    public String getMaxValue()           { return maxValue; }
    public Double getAvgLength()          { return avgLength; }

    // ---- Setters ------------------------------------------------------------

    public void setSemanticType(String semanticType)        { this.semanticType = semanticType; }
    public void setNullRate(double nullRate)                 { this.nullRate = nullRate; }
    public void setCardinality(double cardinality)          { this.cardinality = cardinality; }
    public void setSamples(List<String> samples)            { this.samples = samples; }
    public void setTopValues(List<TopValue> topValues)      { this.topValues = topValues; }
    public void setPatternSample(String patternSample)      { this.patternSample = patternSample; }
    public void setMinValue(String minValue)                { this.minValue = minValue; }
    public void setMaxValue(String maxValue)                { this.maxValue = maxValue; }
    public void setAvgLength(Double avgLength)              { this.avgLength = avgLength; }

    // ---- Builder ------------------------------------------------------------

    public static Builder builder() { return new Builder(); }

    public static class Builder {
        private String semanticType;
        private double nullRate;
        private double cardinality;
        private List<String> samples;
        private List<TopValue> topValues;
        private String patternSample;
        private String minValue;
        private String maxValue;
        private Double avgLength;

        public Builder semanticType(String semanticType)        { this.semanticType = semanticType;   return this; }
        public Builder nullRate(double nullRate)                 { this.nullRate = nullRate;           return this; }
        public Builder cardinality(double cardinality)          { this.cardinality = cardinality;     return this; }
        public Builder samples(List<String> samples)            { this.samples = samples;             return this; }
        public Builder topValues(List<TopValue> topValues)      { this.topValues = topValues;         return this; }
        public Builder patternSample(String patternSample)      { this.patternSample = patternSample; return this; }
        public Builder minValue(String minValue)                { this.minValue = minValue;           return this; }
        public Builder maxValue(String maxValue)                { this.maxValue = maxValue;           return this; }
        public Builder avgLength(Double avgLength)              { this.avgLength = avgLength;         return this; }

        public ColumnMetadata build() {
            return new ColumnMetadata(
                    semanticType, nullRate, cardinality, samples,
                    topValues, patternSample, minValue, maxValue, avgLength
            );
        }
    }

    // ---- equals / hashCode / toString ---------------------------------------

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof ColumnMetadata other)) return false;
        return Double.compare(other.nullRate, nullRate) == 0
                && Double.compare(other.cardinality, cardinality) == 0
                && java.util.Objects.equals(semanticType, other.semanticType)
                && java.util.Objects.equals(samples, other.samples)
                && java.util.Objects.equals(topValues, other.topValues)
                && java.util.Objects.equals(patternSample, other.patternSample)
                && java.util.Objects.equals(minValue, other.minValue)
                && java.util.Objects.equals(maxValue, other.maxValue)
                && java.util.Objects.equals(avgLength, other.avgLength);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(
                semanticType, nullRate, cardinality, samples,
                topValues, patternSample, minValue, maxValue, avgLength
        );
    }

    @Override
    public String toString() {
        return "ColumnMetadata{" +
                "semanticType='" + semanticType + '\'' +
                ", nullRate=" + nullRate +
                ", cardinality=" + cardinality +
                ", samples=" + samples +
                ", topValues=" + topValues +
                ", patternSample='" + patternSample + '\'' +
                ", minValue='" + minValue + '\'' +
                ", maxValue='" + maxValue + '\'' +
                ", avgLength=" + avgLength +
                '}';
    }

    // ---- Nested class: TopValue ---------------------------------------------

    public static class TopValue {

        private String value;
        private long count;

        public TopValue() {}

        public TopValue(String value, long count) {
            this.value = value;
            this.count = count;
        }

        public String getValue() { return value; }
        public long getCount()   { return count; }

        public void setValue(String value) { this.value = value; }
        public void setCount(long count)   { this.count = count; }

        @Override
        public boolean equals(Object o) {
            if (this == o) return true;
            if (!(o instanceof TopValue other)) return false;
            return count == other.count
                    && java.util.Objects.equals(value, other.value);
        }

        @Override
        public int hashCode() {
            return java.util.Objects.hash(value, count);
        }

        @Override
        public String toString() {
            return "TopValue{value='" + value + "', count=" + count + '}';
        }
    }
}