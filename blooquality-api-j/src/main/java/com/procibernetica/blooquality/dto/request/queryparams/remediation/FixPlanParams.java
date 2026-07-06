package com.procibernetica.blooquality.dto.request.queryparams.remediation;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.ws.rs.QueryParam;

@RegisterForReflection
public class FixPlanParams extends PaginationParams {
    @QueryParam("id")
    public Long id;
    @QueryParam("qualityManager")
    public String qualityManager;
}
