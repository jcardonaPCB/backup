package com.procibernetica.blooquality.dto.response.internal.parameterization;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;

import java.util.List;

public class SourceResponse extends BaseEntityDTO {
    public String name;
    public String sourceTable;
    public SubsidiaryResponse subsidiary;
    public List<SourceFieldResponse> sourceFields;
}
