package com.procibernetica.blooquality.dto.request.queryparams.diagnosis;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.ws.rs.QueryParam;

@RegisterForReflection
public class QAAnalysisParams extends PaginationParams {
    @QueryParam("id")
    public Long id;
}
