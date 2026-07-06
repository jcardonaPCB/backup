package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.dto.request.internal.remediation.FixPlanRequest;
import com.procibernetica.blooquality.dto.response.internal.remediation.FixPlanResponse;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlan;
import org.mapstruct.*;

@Mapper(componentModel = MappingConstants.ComponentModel.CDI, uses = {ParameterizationMapper.class, RuleMapper.class}, config = CommonMapperConfig.class)
public interface RemediationMapper {
    FixPlanResponse fromEntityToResponse(FixPlan f);

    @InheritConfiguration(name = "ignoreCommonMappingFields")
    @Mapping(target = "finding", ignore = true)
    @Mapping(target = "fixRule", ignore = true)
    @Mapping(target = "status", ignore = true)
    FixPlan fromRequestToEntity(FixPlanRequest r);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(target = "finding", ignore = true)
    @Mapping(target = "fixRule", ignore = true)
    @Mapping(target = "status", ignore = true)
    void updateEntityFromRequest(FixPlanRequest r, @MappingTarget FixPlan f);
}
