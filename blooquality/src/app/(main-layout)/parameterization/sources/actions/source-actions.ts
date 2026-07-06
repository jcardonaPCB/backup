'use server'

import type { CreateSourceRequest, SourceRelations } from "@/lib/schema/parametization/source"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getSources(searchParams: URLSearchParams) {
  return requester.get<SourceRelations>(`${getConfig().API_URL}/source`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createSource(req: CreateSourceRequest) {
  return requester.post<SourceRelations>(`${getConfig().API_URL}/source`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editSource(id: number, req: CreateSourceRequest) {
  return  requester.put<SourceRelations>(`${getConfig().API_URL}/source/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteSource(id: number) {
  return requester.delete(`${getConfig().API_URL}/source/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}