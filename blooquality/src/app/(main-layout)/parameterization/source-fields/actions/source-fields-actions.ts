'use server'

import type { EditSourceFieldRequest, SourceFieldRelations } from "@/lib/schema/parametization/source-field"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"


export async function getSourceFields(searchParams: URLSearchParams) {
  return requester.get<SourceFieldRelations>(`${getConfig().API_URL}/source-fields`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editSourceField(id: number, req: EditSourceFieldRequest) {
  return  requester.put<SourceFieldRelations>(`${getConfig().API_URL}/source-fields/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}