'use server'
import type { CreateSubsidiaryRequest, SubsidiaryRelations } from "@/lib/schema/parametization/subsidiary"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getSubsidiaries(searchParams: URLSearchParams) {
  return requester.get<SubsidiaryRelations>(`${getConfig().API_URL}/subsidiary`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createSubsidiary(req: CreateSubsidiaryRequest) {
  return requester.post<SubsidiaryRelations>(`${getConfig().API_URL}/subsidiary`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editSubsidiary(id: number, req: CreateSubsidiaryRequest) {
  return  requester.put<SubsidiaryRelations>(`${getConfig().API_URL}/subsidiary/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteSubsidiary(id: number) {
  return requester.delete(`${getConfig().API_URL}/subsidiary/${id}`).json().catch(apiExceptionHandler).then(transformApiResponse).catch(apiExceptionHandler)
}