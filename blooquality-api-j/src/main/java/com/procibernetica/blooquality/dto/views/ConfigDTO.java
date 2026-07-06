package com.procibernetica.blooquality.dto.views;

import io.quarkus.runtime.annotations.RegisterForReflection;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.util.List;
import java.util.UUID;

@Builder
@AllArgsConstructor
@NoArgsConstructor
@RegisterForReflection
public class ConfigDTO {
    public List<RuleConfig> d_rules;
    public List<RuleConfig> r_rules; // can be null on diagnosis

    public record RuleConfig(
            UUID id,
            String expression
    ){}
}
