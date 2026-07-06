import { z } from "zod"
import type { Finding } from "../diagnosis/finding"
import { actionTypesValues, fixPlanPriorityValues, type FixPlanActionType, type FixPlanPriority, type FixPlanStatus } from "../enums"
import type { Rule } from "../rules/rule"
import { paginationSchema } from "../types"

export type FixPlan = {
  id: number,
  actionType: FixPlanActionType,
  qualityManager: string,
  priority: FixPlanPriority,
  status: FixPlanStatus,
  comments: string | null,
  createdAt: Date, 
  updatedAt: Date
}

export type FixPlanRelations = FixPlan & {
  finding: Finding,
  fixRule: Rule
}

export type CreateFixPlanRequest = z.infer<typeof createFixPlanSchema>
export const createFixPlanSchema = z.object({
  actionType: z.enum(actionTypesValues, {message: 'Debe ser un tipo de acción válido'}),
  qualityManager: z.string().nonempty({message: 'El manager de calidad no puede estar vacío'}),
  priority: z.enum(fixPlanPriorityValues, {message: 'Debe ser una prioridad válida'}),
  findingId: z.number().positive({message: 'Un plan de mejora debe tener un hallazgo'}),
  fixRuleId: z.number().positive({message: 'Un plan de mejora debe tener una regla de remediación'}),
  comments: z.string().optional()
})

export type FixPlanFilters = z.infer<typeof _getFixPlanSchema>
export const _getFixPlanSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  qualityManager: z.string().optional()
})

export const getFixPlanSchema = _getFixPlanSchema.partial().merge(paginationSchema)