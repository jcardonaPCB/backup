import { z } from "zod"
import { paginationSchema } from "../types"
import type { UUID } from "node:crypto";

export type QaAnalysis = {
  id: number
  runId: UUID ;
  ruleId: number;
  columnName: string;
  source: string;
  passedCount: number;
  failedCount: number;
  invalidCount: number;
  warningCount: number;
  rowCount: number;
  failedPercent: number;
  outcome: string;
}


export type QasFilters = z.infer<typeof _getQasSchema>
export const _getQasSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
})

export const getQasSchema = _getQasSchema.partial().merge(paginationSchema)