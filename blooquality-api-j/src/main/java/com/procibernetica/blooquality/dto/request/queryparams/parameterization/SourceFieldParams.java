package com.procibernetica.blooquality.dto.request.queryparams.parameterization;

import com.procibernetica.blooquality.annotations.QueryMakerRelation;
import com.procibernetica.blooquality.dto.request.PaginationParams;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.ws.rs.QueryParam;

@RegisterForReflection
public class SourceFieldParams extends PaginationParams {
    @QueryParam("id")
    public Long id;
    @QueryParam("name")
    public String name;
    @QueryParam("internalType")
    public String internalType;
    @QueryParam("friendlyName")
    public String friendlyName;
    @QueryParam("sourceId")
    @QueryMakerRelation(baseEntity = "source", fieldName = "id", needsJoin = false)
    public String sourceId;
}
