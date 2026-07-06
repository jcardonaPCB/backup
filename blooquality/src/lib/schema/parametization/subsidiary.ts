import { z } from "zod"
import { paginationSchema } from "../types"
import type { BlooUser } from "../extra/user"

export type Subsidiary = {
  id: number
  name: string
  nit: string
  contact: string,
  createdAt: Date
  updatedAt: Date
}

export type SubsidiaryRelations = Subsidiary & {
  users: BlooUser[]
}

export type CreateSubsidiaryRequest = z.infer<typeof createSubsidiarySchema>
export const createSubsidiarySchema = z.object({
  name: z.string().nonempty({
    message: 'El nombre no puede estar vacio'
  }),
  nit: z.string().regex(/^\d{5,10}(-\d)?$/, {
    message: 'El NIT debe ser válido según las reglas de la DIAN'
  }), //Check nit valid form but not the validation digit
  contact: z.string().regex(/^\d{7,10}/,{
    message: 'El contacto debe ser un número fijo o un número de celular'
  }), // Valid cellphone or phone
  users: z.object({
    id: z.string().uuid(),
    username: z.string()
  }).array().optional()
})

export const getSubsidiarySchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional(),
  nit: z.string().optional(),
  contact: z.string().optional(),
})
export type CompanyFilters = z.infer<typeof getSubsidiarySchema>

export const getCompanySchema = getSubsidiarySchema.partial().merge(paginationSchema)