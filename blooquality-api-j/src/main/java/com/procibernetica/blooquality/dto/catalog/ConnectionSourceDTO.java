package com.procibernetica.blooquality.dto.catalog;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record ConnectionSourceDTO(
        @NotBlank @JsonProperty("engine_type") String engineType,
        String host,
        Integer port,
        @NotBlank String database,
        String username,
        String password,
        @JsonProperty("schema_name") String schemaName,
        @JsonProperty("service_name") String serviceName
) {}
