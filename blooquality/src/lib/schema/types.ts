
import { z } from "zod"

export type PaginationOptions = {
  page: number
  pageSize: number
}

export type PaginatedResult<T> = {
  total: number
  data: T[]
}

/**
 * The db contains number as serial
 */
export const idParamSchema = z.object({
  id: z.string().transform(val => Number(val))
    .refine(val => Number.isInteger(val) && val > 0)
});

export const uuidParamSchema = z.object({
  id: z.string()
})

export const paginationSchema = z.object({
  page: z.string().transform(val => Number(val))
    .refine(val => Number.isInteger(val) && val >= 0).default("0"),
  pageSize: z.string().transform(val => Number(val))
    .refine(val => Number.isInteger(val) && val >= 10).default("10"),
})