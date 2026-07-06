package com.procibernetica.blooquality.dto.response.internal.parameterization;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.entity.internal.parameterization.*;

import java.util.Set;

public class InformationAssetResponse extends BaseEntityDTO {
    public String name;
    public InformationAssetClassificationType classificationType;
    public InformationAssetConfidentiality confidentiality;
    public String custodian;
    public InformationAssetIntegrity integrity;
    public String dependency;
    public InformationAssetFormat format;
    public InformationAssetLanguage language;
    public UpdateFrequency updateFrequency;
    public SubsidiaryResponse subsidiary;
    public Set<SourceResponse> sources;
}
