import { z } from "zod"
import { sourcefieldStatusValues, type SourceFieldStatus } from "../enums"
import type { FieldType } from "./field-type"
import type { Source } from "./source"
import { paginationSchema } from "../types"

export type SourceField = {
  id: number
  name: string
  internalType: string
  createdAt: Date
  updatedAt: Date
  status: SourceFieldStatus
  friendlyName: string | null
}

export type SourceFieldRelations = SourceField & {
  type: FieldType | null,
  source: Source
}

export type EditSourceFieldRequest = z.infer<typeof editSourceFieldSchema>
export const editSourceFieldSchema = z.object({
  friendlyName: z.string().optional(),
  typeId: z.number({
    message: 'El tipo debe ser válido'
  }).min(1).optional()
})

export const  _getSourceFieldSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional(),
  internalType: z.string().optional(),
  status: z.enum(sourcefieldStatusValues).optional(),
  friendlyName: z.string().optional()
})

export type SourceFieldFilters = z.infer<typeof _getSourceFieldSchema>

export const getSourceFieldSchema = _getSourceFieldSchema.partial().merge(paginationSchema)


export type PatchSourceFieldRequest = z.infer<typeof patchSourceFieldSchema>

export const patchSourceFieldSchema = z.object({
  ids: z.number().array().nonempty({
    message: 'Los ids no pueden estar vacios'
  }),
  status: z.enum(sourcefieldStatusValues, {
    message: 'El estado debe ser válido'
  })
})