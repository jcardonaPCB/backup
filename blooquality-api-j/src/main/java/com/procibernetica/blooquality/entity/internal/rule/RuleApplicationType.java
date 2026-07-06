package com.procibernetica.blooquality.entity.internal.rule;

/**
 * The application of the rule type, the name could be confusing but to be clear:
 * "type" is the process one, this is Diagnosis or Remediation
 * "application type" is the destination of the rule, if the rule evaluates a single field or a whole source "what" thing is the rule being applied to
 */
public enum RuleApplicationType {
    FIELD, SOURCE, PYTHON_FUN, AI_FUN,AI_ENRICHMENT
}
