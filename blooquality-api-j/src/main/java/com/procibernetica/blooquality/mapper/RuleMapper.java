package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.dto.request.internal.rules.*;
import com.procibernetica.blooquality.dto.response.internal.rules.*;
import com.procibernetica.blooquality.entity.internal.rule.*;
import org.mapstruct.*;

@Mapper(componentModel = MappingConstants.ComponentModel.CDI, uses = {ParameterizationMapper.class}, subclassExhaustiveStrategy = SubclassExhaustiveStrategy.RUNTIME_EXCEPTION, config = CommonMapperConfig.class)
public interface RuleMapper {

    @InheritConfiguration(name = "ignoreCommonMappingFields")
    @SubclassMapping(source = SourceRuleRequest.class, target = SourceRule.class)
    @SubclassMapping(source = FieldRuleRequest.class, target = FieldRule.class)
    @SubclassMapping(source = PythonFunRuleRequest.class, target = PythonFunRule.class)
    @SubclassMapping(source = AIFunRuleRequest.class, target = AIFunRule.class)
    @SubclassMapping(source = AIEnrichRuleRequest.class, target = AIEnrichRule.class)
    @Mapping(target = "ruleType", ignore = true)
    @Mapping(target = "contextColumns", ignore = true) // Set manually in service from contextFieldIds
    @Mapping(target = "diagnosisRuleId", ignore = true)

    Rule fromRequestToEntity(RuleRequest r);

    @Mapping(target = "applicationType", source = "applicationType") // Under the hood mapstruct calls the override method
    @SubclassMapping(source = FieldRule.class, target = FieldRuleResponse.class)
    @SubclassMapping(source = SourceRule.class, target = SourceRuleResponse.class)
    @SubclassMapping(source = PythonFunRule.class, target = PythonFunRuleResponse.class)
    @SubclassMapping(source = AIFunRule.class, target = AIFunRuleResponse.class)
    @SubclassMapping(source = AIEnrichRule.class, target = AIEnrichRuleResponse.class)
    RuleResponse fromEntityToResponse(Rule r);

    @InheritConfiguration(name = "ignoreCommonMappingFields")
    RuleType fromRequestToEntity(RuleTypeRequest r);


    RuleTypeResponse fromEntityToResponse(RuleType r);
    ExternalRuleResponse fromEntityToResponse(ExternalRule r);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(ignore = true, target = "type") // The type cannot be changed after creation
    @Mapping(ignore = true, target = "ruleType")
    @Mapping(ignore = true, target = "contextColumns") // Set manually in service from contextFieldIds
    @Mapping(ignore = true, target = "diagnosisRuleId") // Set manually in service
    @Mapping(ignore = true, target = "model") // Set manually in service for AI rule types
    @Mapping(ignore = true, target = "targetColumn") // Set manually in service for AI_ENRICHMENT
    void updateEntityFromRequest(RuleRequest r, @MappingTarget Rule r2);
    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    void updateEntityFromRequest(RuleTypeRequest r, @MappingTarget RuleType r2);
}
