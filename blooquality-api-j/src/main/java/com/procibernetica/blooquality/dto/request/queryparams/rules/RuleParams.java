package com.procibernetica.blooquality.dto.request.queryparams.rules;

import com.procibernetica.blooquality.annotations.QueryMakerRelation;
import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.entity.internal.rule.RuleStatus;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.ws.rs.QueryParam;

@RegisterForReflection
public class RuleParams extends PaginationParams {
    @QueryParam("id")
    public Long id;
    @QueryParam("name")
    public String name;
    @QueryParam("type")
    public RuleTypeEnum type;
    @QueryParam("status")
    public RuleStatus status;
    @QueryParam("ruletypeId")
    @QueryMakerRelation(baseEntity = "ruleType", fieldName = "id", needsJoin = false)
    public Long ruletypeId;
    @QueryParam("sourceFieldId")
    @QueryMakerRelation(baseEntity = "sourceFields", fieldName = "id")
    public Long sourceFieldId;
}
