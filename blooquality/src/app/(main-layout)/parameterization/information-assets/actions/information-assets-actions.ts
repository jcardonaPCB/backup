'use server'
import type { CreateInformationAsset, InformationAssetRelations } from "@/lib/schema/parametization/information-asset"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getInformationAssets(searchParams: URLSearchParams) {
  return requester.get<InformationAssetRelations>(`${getConfig().API_URL}/information-assets`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createInformationAsset(req: CreateInformationAsset) {
  return requester.post<InformationAssetRelations>(`${getConfig().API_URL}/information-assets`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editInformationAsset(id: number, req: CreateInformationAsset) {
  return  requester.put<InformationAssetRelations>(`${getConfig().API_URL}/information-assets/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteInformationAsset(id: number) {
  return requester.delete(`${getConfig().API_URL}/information-assets/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}