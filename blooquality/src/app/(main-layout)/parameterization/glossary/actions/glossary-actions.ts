'use server'

import type { CreateGlossaryRequest, GlossaryRelations } from "@/lib/schema/data/glossary"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"


export async function getGlossary(searchParams: URLSearchParams) {
  return requester.get<GlossaryRelations>(`${getConfig().API_URL}/glossary`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createGlossary(req: CreateGlossaryRequest) {
  return requester.post<GlossaryRelations>(`${getConfig().API_URL}/glossary`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editGlossary(id: number, req: CreateGlossaryRequest) {
  return requester.put<GlossaryRelations>(`${getConfig().API_URL}/glossary/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteGlossary(id: number) {
  return requester.delete(`${getConfig().API_URL}/glossary/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}