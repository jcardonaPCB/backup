package com.procibernetica.blooquality.dto.notebooks;

import com.procibernetica.blooquality.entity.internal.rule.RuleApplicationType;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import lombok.Builder;

import java.util.List;
import java.util.UUID;

@Builder
public class NotebookConfig {
    public List<RuleConfig> rules;
    public List<ImportedRuleConfig> imported;
    public List<SourceConfig> sources;

    @Builder
    public record ImportedRuleConfig(
            UUID id,
            String expression,
            RuleTypeEnum type
    ){}

    @Builder
    public record RuleConfig(
            Long id,
            String expression,
            RuleTypeEnum type,
            RuleApplicationType applicationType,
            String model, // This is just for AI_FUN rules
            List<String> contextColumns, // This is just for AI_FUN rules
            Long diagnosisRuleId, // This is just for REMEDIATION rules
            String targetColumn // This is just for AI_ENRICHMENT rules
    ){}

    @Builder
    public record SourceConfig(
            long id,
            String sourceTable,
            List<FieldConfig> fields,
            List<Long> rules // SourceRule
    ){}

    @Builder
    public record FieldConfig(
        String name,
        String internalType,
        List<Long> rules, // FieldRule
        List<UUID> importedRules
    ){}
}
