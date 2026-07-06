package com.procibernetica.blooquality.dto.response.internal.parameterization;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;

public class SourceFieldResponse extends BaseEntityDTO {
    public String name;
    public String internalType;
    public String friendlyName;
    public FieldTypeResponse type;
    public SourceResponse source;
    public InformationAssetResponse informationAsset; // This is the source field endpoint
}
