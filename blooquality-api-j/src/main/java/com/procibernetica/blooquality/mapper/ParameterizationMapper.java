package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.dto.request.internal.extra.BlooUserRequest;
import com.procibernetica.blooquality.dto.request.internal.parameterization.*;
import com.procibernetica.blooquality.dto.response.internal.extra.BlooUser;
import com.procibernetica.blooquality.dto.response.internal.parameterization.*;
import com.procibernetica.blooquality.entity.internal.parameterization.*;
import org.mapstruct.*;

@Mapper(componentModel = MappingConstants.ComponentModel.CDI, config = CommonMapperConfig.class)
public interface ParameterizationMapper {

    SubsidiaryResponse fromEntityToResponse(Subsidiary s);
    @Mapping(target = "subsidiary.users", ignore = true)
    @Mapping(target = "sourceFields.source", ignore = true)
    @Mapping(target = "sourceFields.informationAsset", ignore = true)
    @Mapping(target = "sourceFields.type", ignore = true)
    SourceResponse fromEntityToResponse(Source s);
    @Mapping(target = "informationAsset.sources", ignore = true)
    @Mapping(target = "informationAsset.subsidiary", ignore = true)
    @Mapping(target = "source.subsidiary", ignore = true)
    @Mapping(target = "source.sourceFields", ignore = true)
    SourceFieldResponse fromEntityToResponse(SourceField s);
    @Mapping(target = "subsidiary.users", ignore = true)
    @Mapping(target = "sources.sourceFields", ignore = true)
    @Mapping(target = "sources.subsidiary", ignore = true)
    InformationAssetResponse fromEntityToResponse(InformationAsset i);
    FieldTypeResponse fromEntityToResponse(FieldType f);

    @Mapping(target = "id", source = "userId")
    BlooUser fromEntityToResponse(SubsidiaryUsers u);

    @Mapping(target = "userId", source = "id")
    SubsidiaryUsers fromRequestToEntity(BlooUserRequest b);
    Subsidiary fromRequestToEntity(SubsidiaryRequest s);
    Source fromRequestToEntity(SourceRequest r);
    InformationAsset fromRequestToEntity(InformationAssetRequest r);
    FieldType fromRequestToEntity(FieldTypeRequest r);


    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(target = "users", ignore = true)
    void updateEntityFromRequest(SubsidiaryRequest r, @MappingTarget Subsidiary s);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(target = "sourceTable", ignore = true) // After source creation is not possible to modify the table
    void updateEntityFromRequest(SourceRequest r, @MappingTarget Source s);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    void updateEntityFromRequest(SourceFieldRequest r, @MappingTarget SourceField s);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    void updateEntityFromRequest(InformationAssetRequest r, @MappingTarget InformationAsset s);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    void updateEntityFromRequest(FieldTypeRequest r, @MappingTarget FieldType s);



}
