'use server'
import type { CreateRuleTypeRequest, RuleType } from "@/lib/schema/rules/rule-type"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getRuleType(searchParams: URLSearchParams) {
  return requester.get<RuleType>(`${getConfig().API_URL}/rule-type`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createRuleType(req: CreateRuleTypeRequest) {
  return requester.post<RuleType>(`${getConfig().API_URL}/rule-type`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editRuleType(id: number, req: CreateRuleTypeRequest) {
  return requester.put<RuleType>(`${getConfig().API_URL}/rule-type/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteRuleType(id: number) {
  return requester.delete(`${getConfig().API_URL}/rule-type/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}