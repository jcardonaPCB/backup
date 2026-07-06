'use server'

import type { CreateRuleRequest, RuleRelations } from "@/lib/schema/rules/rule"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getRules(searchParams: URLSearchParams) {
  return requester.get<RuleRelations>(`${getConfig().API_URL}/rules`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createRule(req: CreateRuleRequest) {
  return requester.post<RuleRelations>(`${getConfig().API_URL}/rules`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editRule(id: number, req: CreateRuleRequest) {
  return  requester.put<RuleRelations>(`${getConfig().API_URL}/rules/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteRule(id: number) {
  return requester.delete(`${getConfig().API_URL}/rules/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}