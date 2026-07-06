/**
 * This file reflects the frontend labels of the database enums, imports directly from the internal schema to avoid unnecessary duplication
 * On backend separation that enums should be moved to this folder to keep a separation
 */

import type {
  ClassificationType,
  Confidentiality,
  Format,
  Integrity,
  Language,
  UpdateFrequency,
  SourceFieldStatus,
  RuleDimension,
  RuleStatus,
  RuleTypeType,
  FindingStatus,
  FixPlanActionType,
  FixPlanPriority,
  FixPlanStatus,
  CronJobStatus,
  CronJobType,
  CronJobFrequency,
  RuleModel
} from "@/lib/schema/enums";

export const ClassificationLabels: Record<ClassificationType, string> = {
  HIGH: 'Alto',
  LOW: 'Bajo',
  MEDIUM: 'Medio'
}

export const ConfidentialityLabels: Record<Confidentiality, string> = {
  HIGH: 'Alto',
  LOW: 'Bajo',
  MEDIUM: 'Medio'
}

export const IntegrityLabels: Record<Integrity, string> = {
  HIGH: 'Alto',
  LOW: 'Bajo',
  MEDIUM: 'Medio'
}

export const LanguageLabels: Record<Language, string> = {
  SPANISH: 'Español',
  ENGLISH: 'Inglés',
  FRENCH: 'Francés',
  GERMAN: 'Alemán',
  ITALIAN: 'Italiano',
  OTHER: 'Otro',
}

export const FormatLabels: Record<Format, string> = {
  POSTGRES: 'Base de datos'
}

export const UpdateFrequencyLabels: Record<UpdateFrequency, string> = {
  DAILY: 'Diario',
  MONTHLY: 'Mensual',
  QUARTERLY: 'Trimestral',
  WEEKLY: 'Semanal'
}

export const SourceFieldStatusLabels: Record<SourceFieldStatus, string> = {
  ANALYSIS: 'Análisis',
  NORMAL: 'Inactivo'
}


// Rule enums

export const RuleDimensionLabels: Record<RuleDimension, string> = {
  COMPLETENESS: 'Completitud',
  CONSISTENCY: 'Consistencia',
  VALIDITY: 'Validez',
  ACCURACY: 'Exactitud',
  UNIQUENESS: 'Unicidad',
  INTEGRITY: 'Integridad'
}
export const RuleStatusLabels: Record<RuleStatus, string> = {
  ACTIVE: 'Activo',
  INACTIVE: 'Inactivo',
}
export const RuleTypeLabels: Record<RuleTypeType, string> = {
  DIAGNOSIS: 'Diagnóstico',
  REMEDIATION: 'Remediación'
}
export const RuleModelLabels: Record<RuleModel, string> = {
  'gemini-2.5-pro': 'gemini-2.5-pro',
}

// Diagnosis enums 

export const FindingStatusLabels: Record<FindingStatus, string> = {
  ACTIVE: "Activo",
  INACTIVE: "Inactivo"
}

// FixPlan enums

export const FixPlanActionLabels: Record<FixPlanActionType, string> = {
  AREA_PERSON: 'Gestión área o persona',
  CLEANING: 'Limpieza',
  ENRICHMENT: 'Enriquecimiento',
  FIX: 'Remediación'
}

export const FixPlanPriorityLabels: Record<FixPlanPriority, string> = {
  HIGH: 'Alto',
  LOW: 'Bajo',
  MEDIUM: 'Medio'
}

export const FixPlanStatusLabels: Record<FixPlanStatus, string> = {
  ANALYSIS: 'Análisis',
  CLOSING: 'Cierre',
  DEPLOYMENT: 'Despliegue',
  DEVELOPMENT: 'Desarrollo',
  TESTING: 'Pruebas'
}

// Config enums
export const CronJobStatusLabels: Record<CronJobStatus, string> = {
  ACTIVE: 'Activo',
  INACTIVE: 'Inactivo'
}

export const CronJobTypeLabels: Record<CronJobType, string> = {
  DIAGNOSIS: 'Diagnóstico',
  PROFILING: 'Perfilado',
  REMEDIATION: 'Remediación'
}

export const CronJobFrequencyLabels: Record<CronJobFrequency, string> = {
  DAILY: 'Diario',
  MONTHLY: 'Mensual',
  WEEKLY: 'Semanal',
  YEARLY: 'Anual'
}