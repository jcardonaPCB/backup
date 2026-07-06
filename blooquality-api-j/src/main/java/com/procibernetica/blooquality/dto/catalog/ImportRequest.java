package com.procibernetica.blooquality.dto.catalog;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record ImportRequest(
        @NotBlank @JsonProperty("connection_id") String connectionId,
        @NotBlank @JsonProperty("schema_name") String schemaName,
        @NotBlank @JsonProperty("source_table") String sourceTable,
        @JsonProperty("target_table") String targetTable,
        @Pattern(regexp = "skip|overwrite") @JsonProperty("if_exists") String ifExists
) {}
