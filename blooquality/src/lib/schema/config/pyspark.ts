import type { UUID } from "node:crypto"

export type JobSubmitResponse = {
  job_id: UUID
}

export type JobStatusResponse = {
  id: UUID
  status: string
  details: string | null
}