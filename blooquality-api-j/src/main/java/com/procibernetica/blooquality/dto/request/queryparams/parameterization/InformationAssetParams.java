package com.procibernetica.blooquality.dto.request.queryparams.parameterization;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import io.quarkus.runtime.annotations.RegisterForReflection;

@RegisterForReflection
public class InformationAssetParams extends PaginationParams {
    public Long id;
    public String name;
    public String custodian;
    public String dependency;
}
