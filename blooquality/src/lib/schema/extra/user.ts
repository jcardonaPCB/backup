import type { UUID } from "node:crypto"
import { z } from "zod"

export type BlooUser = {
  username: string
  id: UUID,
}

export const blooUserFilterSchema = z.object({
  username: z.string()
})
