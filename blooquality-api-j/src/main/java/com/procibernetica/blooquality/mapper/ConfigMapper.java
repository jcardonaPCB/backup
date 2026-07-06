package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.dto.request.config.CronJobRequest;
import com.procibernetica.blooquality.dto.response.config.CronJobResponse;
import com.procibernetica.blooquality.entity.config.CronJob;
import org.mapstruct.*;

@Mapper(componentModel = MappingConstants.ComponentModel.CDI, uses = {ParameterizationMapper.class}, config = CommonMapperConfig.class)
public interface ConfigMapper {
    @InheritConfiguration(name = "ignoreCommonMappingFields")
    @Mapping(target = "status", ignore = true)
    @Mapping(target = "informationAsset", ignore = true)
    CronJob fromRequestToEntity(CronJobRequest request);

    CronJobResponse fromEntityToResponse(CronJob c);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(target = "status", ignore = true)
    @Mapping(target = "informationAsset", ignore = true)
    void updateEntityFromRequest(CronJobRequest r, @MappingTarget CronJob c);

}
