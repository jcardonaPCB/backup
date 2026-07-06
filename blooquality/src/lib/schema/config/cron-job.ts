import { z } from "zod"
import { cronJobFrequencyValues, cronJobTypeValues, type CronJobFrequency, type CronJobType } from "../enums"
import type { InformationAsset } from "../parametization/information-asset"
import { paginationSchema } from "../types"

export type CronJob = {
  id: number
  type: CronJobType
  frequency: CronJobFrequency,
  createdAt: Date
  updatedAt: Date 
}

export type CronJobRelations = CronJob & {
  informationAsset: InformationAsset
}

export type CreateCronJobRequest = z.infer<typeof createCronJobSchema>
export const createCronJobSchema = z.object({
  type: z.enum(cronJobTypeValues, {message: 'El tipo debe ser válido'}),
  frequency: z.enum(cronJobFrequencyValues, {message: 'La frecuencia no debe estar ausente'}),
  informationAssetId: z.number().positive({message: 'La automatización depende de un activo de información'})
})

export type CronJobFilters = z.infer<typeof _getCronJobSchema>
export const _getCronJobSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  type: z.enum(cronJobTypeValues).optional(),
  frequency: z.enum(cronJobFrequencyValues).optional()
})

export const getCronJobSchema = _getCronJobSchema.partial().merge(paginationSchema)
