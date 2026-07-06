import { z } from "zod"

export type FieldType = {
  id: number
  name: string
  createdAt: Date
  updatedAt: Date
}

export type CreateFieldTypeRequest = z.infer<typeof createFieldTypeSchema>
export const createFieldTypeSchema = z.object({
  name:  z.string({
    message: 'El nombre debe existir'
  })
})