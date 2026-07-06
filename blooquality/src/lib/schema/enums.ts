// SourceField Enums
export type SourceFieldStatus = "NORMAL" | "ANALYSIS"

export const sourcefieldStatusValues = ['NORMAL', 'ANALYSIS'] as const
export type SourceFieldStatusType = typeof sourcefieldStatusValues[number]

// Active assets enums. May seem repetitive BUT, if one changes is not that hard to modify
export const classificationTypeValues = ['HIGH', 'MEDIUM', 'LOW'] as const
export type ClassificationType = typeof classificationTypeValues[number]

export const confidentialityValues = ['HIGH', 'MEDIUM', 'LOW'] as const
export type Confidentiality = typeof classificationTypeValues[number]

export const integrityValues = ['HIGH', 'MEDIUM', 'LOW'] as const
export type Integrity = typeof integrityValues[number]

export const languageValues = ['SPANISH', 'ENGLISH', 'FRENCH', 'GERMAN', 'ITALIAN', 'OTHER'] as const
export type Language = typeof languageValues[number]

// *The only atm, should use it tho, when it changes update the value in the db too
export const formatValues = ['POSTGRES'] as const
export type Format = typeof formatValues[number]

export const updateFrequencyValues = ['DAILY', 'WEEKLY', 'MONTHLY', 'QUARTERLY'] as const
export type UpdateFrequency = typeof updateFrequencyValues[number]

// Rule enums

export const ruleDimensionValues = ['COMPLETENESS', 'VALIDITY', 'CONSISTENCY', 'ACCURACY', 'UNIQUENESS', 'INTEGRITY'] as const
export type RuleDimension = typeof ruleDimensionValues[number]

export const ruleTypeEnumValues = ['DIAGNOSIS', 'REMEDIATION'] as const
export type RuleTypeType = typeof ruleTypeEnumValues[number] // The name trying to not be confused with the type and table 'RuleType'

export const ruleStatusValues = ['INACTIVE', 'ACTIVE'] as const
export type RuleStatus = typeof ruleStatusValues[number]

export const ruleApplicationValues = ["FIELD", "SOURCE", "PYTHON_FUN", "AI_FUN", "AI_ENRICHMENT"] as const
export type RuleApplicationType = typeof ruleApplicationValues[number]

export const ruleModelValues = ['gemini-2.5-pro'] as const
export type RuleModel = typeof ruleModelValues[number]

// Diagnosis enums

export const findingStatusValues = ['ACTIVE', 'INACTIVE'] as const
export type FindingStatus = typeof findingStatusValues[number]


// FixPlan enums
export const actionTypesValues = ['FIX', 'CLEANING', 'ENRICHMENT', 'AREA_PERSON'] as const
export type FixPlanActionType = typeof actionTypesValues[number]

export const fixPlanPriorityValues = ['LOW', 'MEDIUM', 'HIGH'] as const
export type FixPlanPriority = typeof fixPlanPriorityValues[number]

export const fixPlanStatusValues = ['ANALYSIS', 'DEVELOPMENT', 'TESTING', 'DEPLOYMENT', 'CLOSING'] as const // ! THE ORDER MATTERS !
export type FixPlanStatus = typeof fixPlanStatusValues[number]

// Config enums
export const cronJobTypeValues = ['DIAGNOSIS', 'REMEDIATION', 'PROFILING'] as const
export type CronJobType = typeof cronJobTypeValues[number]

export const cronJobFrequencyValues = ['DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY'] as const
export type CronJobFrequency = typeof cronJobFrequencyValues[number]

export const cronJobStatusValues = ['ACTIVE', 'INACTIVE'] as const
export type CronJobStatus = typeof cronJobStatusValues[number]