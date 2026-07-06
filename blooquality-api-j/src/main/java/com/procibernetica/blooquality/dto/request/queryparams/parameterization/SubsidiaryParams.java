package com.procibernetica.blooquality.dto.request.queryparams.parameterization;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.validation.constraints.Min;
import jakarta.ws.rs.QueryParam;

@RegisterForReflection
public class SubsidiaryParams extends PaginationParams {
    @Min(0)
    @QueryParam("id")
    public Long id;

    @QueryParam("name")
    public String name;
    @QueryParam("nit")
    public String nit;
    @QueryParam("contact")
    public String contact;
}
