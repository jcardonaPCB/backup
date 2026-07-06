'use server'

import type { CreateFixPlanRequest, FixPlanRelations } from "@/lib/schema/plans/fix-plans"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getPlans(searchParams: URLSearchParams) {
  return requester.get<FixPlanRelations>(`${getConfig().API_URL}/plan`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createPlan(req: CreateFixPlanRequest) {
  return requester.post<FixPlanRelations>(`${getConfig().API_URL}/plan`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editPlan(id: number, req: CreateFixPlanRequest) {
  return requester.put<FixPlanRelations>(`${getConfig().API_URL}/plan/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function advancePlan(id: number) {
  return requester.patch<FixPlanRelations>(`${getConfig().API_URL}/plan/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deletePlan(id: number) {
  return requester.delete(`${getConfig().API_URL}/plan/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}