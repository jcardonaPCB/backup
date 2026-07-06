'use server'
import type { CreateFindingRequest, FindingRelations, FindingRun } from "@/lib/schema/diagnosis/finding"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getFindings(searchParams: URLSearchParams) {
  return requester.get<FindingRelations>(`${getConfig().API_URL}/findings`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createFinding(req: CreateFindingRequest) {
  return requester.post<FindingRelations>(`${getConfig().API_URL}/findings`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editFinding(id: number, req: CreateFindingRequest) {
  return requester.put<FindingRelations>(`${getConfig().API_URL}/findings/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteFinding(id: number) {
  return requester.delete(`${getConfig().API_URL}/findings/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function getFindingRuns(searchParams: URLSearchParams) {
  return requester.get<FindingRun>(`${getConfig().API_URL}/findings/runs`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}