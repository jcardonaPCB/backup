package com.procibernetica.blooquality.dto.response.internal.diagnosis;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.dto.response.internal.parameterization.InformationAssetResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.RuleResponse;
import com.procibernetica.blooquality.entity.internal.diagnosis.FindingStatus;

import java.time.LocalDate;

public class FindingResponse extends BaseEntityDTO {
    public String name;
    public String description;
    public String analysis;
    public LocalDate date;
    public FindingStatus status;

    public InformationAssetResponse informationAsset;
    public SourceFieldResponse sourceField;
    public RuleResponse rule;
}
