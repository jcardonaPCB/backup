package com.procibernetica.blooquality.mapper;

import com.procibernetica.blooquality.dto.request.data.GlossaryRequest;
import com.procibernetica.blooquality.dto.response.data.GlossaryResponse;
import com.procibernetica.blooquality.entity.data.Glossary;
import org.mapstruct.*;

@Mapper(componentModel = MappingConstants.ComponentModel.CDI, uses = {ParameterizationMapper.class}, config = CommonMapperConfig.class)
public interface DataMapper {
    @InheritConfiguration(name = "ignoreCommonMappingFields")
    @Mapping(target = "sourceFields", ignore = true)
    Glossary fromRequestToEntity(GlossaryRequest r);

    GlossaryResponse fromEntityToResponse(Glossary r);

    @InheritConfiguration(name = "ignoreCommonUpdateFields")
    @Mapping(target = "sourceFields", ignore = true)
    void updateEntityFromRequest(GlossaryRequest r, @MappingTarget Glossary g);
}
