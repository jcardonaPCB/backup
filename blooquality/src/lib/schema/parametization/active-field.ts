import { z } from "zod"
import type { InformationAsset } from "./information-asset"
import { paginationSchema } from "../types"
import type { SourceRelations } from "./source"

export type ActiveField = {
  id: number
  name: string
  internalType: string,
  createdAt: Date
  updatedAt: Date
}

export type ActiveFieldRelations = ActiveField & {
  informationAsset: InformationAsset | null
  source: SourceRelations | null
}

export type PatchActiveFieldRequest = z.infer<typeof patchActiveFieldSchema>
export const patchActiveFieldSchema = z.object({
  informationAssetId: z.number()
})


export const  _getActiveFieldSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional(),
  internalType: z.string().optional(),
})

export type ActiveFieldFilters = z.infer<typeof _getActiveFieldSchema>

export const getActiveFieldSchema = _getActiveFieldSchema.partial().merge(paginationSchema)