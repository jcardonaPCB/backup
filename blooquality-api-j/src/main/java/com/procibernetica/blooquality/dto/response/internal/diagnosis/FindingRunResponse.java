package com.procibernetica.blooquality.dto.response.internal.diagnosis;

import com.procibernetica.blooquality.entity.internal.rule.RuleDimension;

import java.time.OffsetDateTime;
import java.util.UUID;

public class FindingRunResponse {
    public Integer id;
    public UUID runId;
    public OffsetDateTime executionDate;

    public Long ruleId;
    public String ruleName;
    public RuleDimension ruleDimension;

    public String columnName;
    public String sourceName;
    public Long sourceFieldId;
    public String sourceFieldFriendlyName;

    public Integer passedCount;
    public Integer failedCount;
    public Integer invalidCount;
    public Integer warningCount;
    public Long rowCount;
    public Long findingsCount;
    public Double failedPercent;
    public String severityLevel;
    public String outcome;
    public String findingDescription;
}
