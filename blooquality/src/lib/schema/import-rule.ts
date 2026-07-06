import type { SourceField } from "@/lib/schema/parametization/source-field"
import type { UUID } from "node:crypto"

export type ImportedRule = {
  externalRule: UUID
  sf: SourceField
}