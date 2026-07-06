package com.procibernetica.blooquality.dto.response.data;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.dto.response.internal.parameterization.SourceFieldResponse;

import java.util.Set;

public class GlossaryResponse extends BaseEntityDTO {
    public String name;
    public String description;
    public Set<SourceFieldResponse> sourceFields;
}
