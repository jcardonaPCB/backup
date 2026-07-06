import type { UUID } from "node:crypto"

export type RemediationResult = {
  id: number
  runId: UUID
  originalPk: string
  columnName: string
  oldValue: string
  newValue: string
  ruleId: number
}