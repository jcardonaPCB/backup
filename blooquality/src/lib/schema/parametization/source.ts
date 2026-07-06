import { z } from "zod"
import { paginationSchema } from "../types"
import type { Subsidiary } from "./subsidiary"
import type { SourceField } from "./source-field"

export type Source = {
  id: number
  name: string
  sourceTable: string
  createdAt: Date
  updatedAt: Date
}

export type SourceRelations = Source & {
  subsidiary: Subsidiary
  sourceFields: SourceField[]
}

export type CreateSourceRequest = z.infer<typeof createSourceSchema>
export const createSourceSchema = z.object({
  name: z.string().nonempty({
    message: 'El nombre no puede estar vacio'
  }),
  sourceTable: z.string().nonempty({ //This is checked at api level to avoid doing api request validation on excess
    message: 'La tabla de origen no puede estar vacia'
  }), //Check nit valid form but not the validation digit
  subsidiaryId: z.number({message: "Una fuente debe estar asociada a una filial"}).positive()
})


export const _getSourceSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional(),
})
export type SourceFilters = z.infer<typeof _getSourceSchema>

export const getSourceSchema = _getSourceSchema.partial().merge(paginationSchema)