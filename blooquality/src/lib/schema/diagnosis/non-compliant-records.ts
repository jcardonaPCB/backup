import { z } from "zod"
import type { RuleDimension } from "../enums"
import type { InformationAsset } from "../parametization/information-asset"
import type { SourceField } from "../parametization/source-field"
import type { Rule } from "../rules/rule"
import type { QaAnalysis } from "./qa-analysis"
import { paginationSchema } from "../types"
import type { FixPlan } from "../plans/fix-plans"

/**
 * @deprecate to be removed
 */
export type NonCompliantRecords = {
  id: number,
  key: string,
  name: string,
  dimension: RuleDimension,
  analysisDate: Date,
  fixDate: Date | null,
  status: number, // TODO Should be an enum or boolean, changed because of the notebook...
  createdAt: Date
  updatedAt: Date,
  fixedField: string | null // TODO check if it can be null
}

/**
 * @deprecate to be removed
 */
export type NonCompliantRecordsRelations = NonCompliantRecords & {
  rule: Rule,
  qaAnalysis: QaAnalysis,
  sourceField: SourceField,
  informationAsset: InformationAsset,
  fixPlan: FixPlan | null
}

export type NonCompliantRecordsFilters = z.infer<typeof _getNonCompliantRecordsSchema>
export const _getNonCompliantRecordsSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  key: z.string().optional(),
  name: z.string().optional(),
  fixed: z.boolean().optional()
})

export const getNonCompliantRecordsSchema = _getNonCompliantRecordsSchema.partial().merge(paginationSchema)