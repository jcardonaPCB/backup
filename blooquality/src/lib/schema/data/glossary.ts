import { z } from "zod"
import { paginationSchema } from "../types"
import type { SourceField } from "../parametization/source-field"

export type Glossary = {
  id: number
  name: string
  description: string
  createdAt: Date
  updatedAt: Date
}

export type GlossaryRelations = Glossary & {
  sourceFields: SourceField[]
}

export type CreateGlossaryRequest = z.infer<typeof createGlossarySchema>
export const createGlossarySchema = z.object({
  name: z.string().nonempty({
    message: 'El nombre no puede estar vacio y debe ser único'
  }),
  description: z.string().nonempty({
    message: 'El significado debe estar presente'
  }),
  sourceFieldIds: z.number().positive({message: 'El activo de información debe ser válido'}).array()
})

export type GlossaryFilters = z.infer<typeof _getGlossarySchema>
export const _getGlossarySchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional()
})

export const getGlossarySchema = _getGlossarySchema.partial().merge(paginationSchema)