package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.entity.internal.BaseEntity;
import org.mapstruct.MapperConfig;
import org.mapstruct.Mapping;
import org.mapstruct.MappingTarget;

/**
 * Base interface that provides general config for all mappers
 * the main purpose is to ignore common fields among all mappings, eg createdAt, Id, etc
 */
@MapperConfig
public interface CommonMapperConfig {

    @Mapping(target = "id", ignore = true)
    @Mapping(target = "createdAt", ignore = true)
    @Mapping(target = "updatedAt", ignore = true)
    void ignoreCommonUpdateFields(Object object, @MappingTarget Object objectu);

    @Mapping(target = "id", ignore = true)
    @Mapping(target = "createdAt", ignore = true)
    @Mapping(target = "updatedAt", ignore = true)
    BaseEntity ignoreCommonMappingFields(Object obj);

}
