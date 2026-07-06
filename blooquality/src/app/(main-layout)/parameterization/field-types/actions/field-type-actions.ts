'use server'
import type { CreateFieldTypeRequest, FieldType } from "@/lib/schema/parametization/field-type"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getFieldType(searchParams: URLSearchParams) {
  return requester.get<FieldType>(`${getConfig().API_URL}/field-type`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createFieldType(req: CreateFieldTypeRequest) {
  return requester.post<FieldType>(`${getConfig().API_URL}/field-type`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editFieldType(id: number, req: CreateFieldTypeRequest) {
  return  requester.put<FieldType>(`${getConfig().API_URL}/field-type/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteFieldType(id: number) {
  return requester.delete(`${getConfig().API_URL}/field-type/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}