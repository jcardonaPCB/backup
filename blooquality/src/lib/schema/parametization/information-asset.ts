import { z } from "zod"
import {
  classificationTypeValues, confidentialityValues, formatValues, integrityValues,
  languageValues,
  updateFrequencyValues,
  type ClassificationType, type Confidentiality, type Format, type Integrity, type Language, type UpdateFrequency
} from "../enums"
import type { Subsidiary } from "./subsidiary"
import type { Source } from "./source"
import { paginationSchema } from "../types"


export type InformationAsset = {
  id: number
  name: string
  classificationType: ClassificationType
  confidentiality: Confidentiality
  custodian: string
  integrity: Integrity
  dependency: string
  format: Format
  language: Language
  updateFrequency: UpdateFrequency
  createdAt: Date
  updatedAt: Date
}

export type InformationAssetRelations = InformationAsset & {
  subsidiary: Subsidiary,
  sources: Source[]
}

export type CreateInformationAsset = z.infer<typeof createInformationAssetSchema>
export const createInformationAssetSchema = z.object({
  name: z.string().nonempty({
    message: 'El nombre debe ser válido y único'
  }),
  classificationType: z.enum(classificationTypeValues, {
    message: 'El tipo de clasificación debe ser válido'
  }),
  confidentiality: z.enum(confidentialityValues, {
    message: 'La confidencialidad debe ser válida'
  }),
  custodian: z.string().nonempty({
    message: 'El encargado no puede estar vacio'
  }),
  integrity: z.enum(integrityValues, {
    message: 'La integridad debe ser válida'
  }),
  dependency: z.string().nonempty({
    message: 'El área debe ser válida'
  }),
  format: z.enum(formatValues, {
    message: 'El formato debe ser "POSTGRES" por ahora'
  }),
  language: z.enum(languageValues, {
    message: 'El lenguaje debe ser válido'
  }),
  updateFrequency: z.enum(updateFrequencyValues, {
    message: 'La frecuencia de actualización debe ser válida'
  }),
  subsidiaryId: z.number().min(1, {
    message: 'La filial debe ser válida'
  }),
  sourceIds: z.number().min(1, {
    message: 'La fuente debe ser válida'
  }).array().nonempty({
    message: 'El activo de información depende de una o más fuentes'
  }),
})


export const _getInformationAsset = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional(),
  custodian: z.string().optional(),
  dependency: z.string().optional()
})
export type InformationAssetFilters = z.infer<typeof _getInformationAsset>

export const getInformationAssetSchema = _getInformationAsset.partial().merge(paginationSchema)