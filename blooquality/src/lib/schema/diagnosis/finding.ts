import { z } from "zod"
import { findingStatusValues, ruleDimensionValues, type FindingStatus, type RuleDimension } from "../enums"
import type { InformationAsset } from "../parametization/information-asset"
import type { Rule } from "../rules/rule"
import { paginationSchema } from "../types"
import type { SourceField } from "../parametization/source-field"

export type Finding = {
  id: number
  name: string
  description: string
  analysis: string
  date: Date,
  status: FindingStatus
  createdAt: Date, 
  updatedAt: Date
}

export type FindingRelations = Finding & {
  informationAsset: InformationAsset,
  sourceField: SourceField,
  rule: Rule
}

export type CreateFindingRequest = z.infer<typeof createFindingSchema>
export const createFindingSchema = z.object({
  name: z.string().nonempty({message: 'El hallazgo necesita un nombre'}),
  informationAssetId: z.number({message: "El activo no puede estar ausente"}).positive(),
  sourceFieldId: z.number({message: "El campo no debe estar vacio"}).positive(),
  ruleId: z.number({message: "La regla no puede estar vacía"}),
  description: z.string().nonempty({message: "La descripción debe estar presente"}),
  analysis: z.string().nonempty({message: "El análisis debe estar presente"}),
  date: z.date({message: "La fecha del hallazgo no debe estar vacía", coerce: true}),
  status: z.enum(findingStatusValues, {message: "El estado debe tener un valor válido"})
})

export type FindingsFilters = z.infer<typeof _getFindingsSchema>
export const _getFindingsSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional()
})

export const getFindingsSchema = _getFindingsSchema.partial().merge(paginationSchema)

// ─── Hallazgos por ejecución (bq_results.diagnosis) ──────────────────────────

export type FindingRun = {
  id: number
  runId: string
  executionDate: string
  ruleId: number | null
  ruleName: string | null
  ruleDimension: RuleDimension | null
  columnName: string
  sourceName: string
  sourceFieldId: number | null
  sourceFieldFriendlyName: string | null
  passedCount: number
  failedCount: number
  invalidCount: number
  warningCount: number
  rowCount: number
  findingsCount: number
  failedPercent: number
  severityLevel: 'Alto' | 'Medio' | 'Bajo' | 'None'
  outcome: string
  findingDescription: string
}

export const _getFindingRunsSchema = z.object({
  ruleId: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  sourceFieldId: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  dimension: z.enum(ruleDimensionValues).optional(),
  dateFrom: z.string().optional(),
  dateTo: z.string().optional(),
  onlyFindings: z.coerce.boolean().optional(),
  sortBy: z.enum(['date', 'rule', 'field', 'dimension']).optional(),
  sortDirection: z.enum(['asc', 'desc']).optional(),
})

export type FindingRunsFilters = z.infer<typeof _getFindingRunsSchema>

export const getFindingRunsSchema = _getFindingRunsSchema.partial().merge(paginationSchema)