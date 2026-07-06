package com.procibernetica.blooquality.dto.request.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.parameterization.*;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;

public class InformationAssetRequest {
    @NotEmpty
    public String name;

    @NotNull
    public InformationAssetClassificationType classificationType;

    @NotNull
    public InformationAssetConfidentiality confidentiality;

    @NotEmpty
    public String custodian;

    @NotNull
    public InformationAssetIntegrity integrity;

    @NotEmpty
    public String dependency;

    @NotNull
    public InformationAssetFormat format;

    @NotNull
    public InformationAssetLanguage language;

    @NotNull
    public UpdateFrequency updateFrequency;

    @NotNull
    @Min(1)
    public Long subsidiaryId;

    @NotNull
    @Size(min = 1)
    public List<Long> sourceIds;

}
