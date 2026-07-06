package com.procibernetica.blooquality.dto.request.queryparams.diagnosis;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.entity.internal.rule.RuleDimension;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.ws.rs.QueryParam;

import java.time.LocalDate;

@RegisterForReflection
public class FindingRunParams extends PaginationParams {
    @QueryParam("ruleId")
    public Long ruleId;

    @QueryParam("sourceFieldId")
    public Long sourceFieldId;

    @QueryParam("dimension")
    public RuleDimension dimension;

    @QueryParam("dateFrom")
    public LocalDate dateFrom;

    @QueryParam("dateTo")
    public LocalDate dateTo;

    @QueryParam("onlyFindings")
    public Boolean onlyFindings = true;

    /** "date" | "rule" | "field" | "dimension" — default "date" */
    @QueryParam("sortBy")
    public String sortBy;

    /** "asc" | "desc" — default "desc" */
    @QueryParam("sortDirection")
    public String sortDirection;
}
