package com.procibernetica.blooquality.dto.request.internal.diagnosis;

import com.procibernetica.blooquality.entity.internal.diagnosis.FindingStatus;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import java.time.LocalDate;

public class FindingRequest {
    @NotEmpty
    public String name;
    @Min(0)
    public Long informationAssetId;
    @Min(0)
    public Long sourceFieldId;
    @Min(0)
    public Long ruleId;
    @NotEmpty
    public String description;
    @NotEmpty
    public String analysis;
    @NotNull
    public LocalDate date;
    @NotNull
    public FindingStatus status;
}
