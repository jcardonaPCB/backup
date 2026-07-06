import { z } from "zod"

export type RuleType = {
  id: number
  name: string
  createdAt: Date
  updatedAt: Date
}

export type CreateRuleTypeRequest = z.infer<typeof createRuleTypeSchema>
export const createRuleTypeSchema = z.object({
  name:  z.string({
    message: 'El nombre debe existir'
  })
})