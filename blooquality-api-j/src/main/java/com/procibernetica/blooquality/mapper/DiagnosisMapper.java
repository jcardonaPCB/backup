package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.dto.request.internal.diagnosis.FindingRequest;
import com.procibernetica.blooquality.dto.response.internal.diagnosis.FindingResponse;
import com.procibernetica.blooquality.entity.internal.diagnosis.Finding;
import org.mapstruct.*;

@Mapper(componentModel = MappingConstants.ComponentModel.CDI, uses = {ParameterizationMapper.class, RuleMapper.class}, config = CommonMapperConfig.class)
public interface DiagnosisMapper {
    @InheritConfiguration(name = "ignoreCommonMappingFields")
    @Mapping(target = "informationAsset", ignore = true)
    @Mapping(target = "rule", ignore = true)
    @Mapping(target = "sourceField", ignore = true)
    @Mapping(target = "fixPlan", ignore = true)
    Finding fromRequestToEntity(FindingRequest r);

    FindingResponse fromEntityToResponse(Finding f);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(target = "informationAsset", ignore = true)
    @Mapping(target = "rule", ignore = true)
    @Mapping(target = "sourceField", ignore = true)
    @Mapping(target = "fixPlan", ignore = true)
    void updateEntityFromRequest(FindingRequest r, @MappingTarget Finding f);
}
