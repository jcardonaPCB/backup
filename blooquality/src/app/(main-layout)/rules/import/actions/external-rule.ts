'use server'
// An external rule is the entity in the service as is
// An imported one is the reference to an external with my tenant status, this is the SourceFields
import { requester } from "@/lib/utils/requester";
import type { ExternalRule, ExternalRuleRequest } from "@/lib/schema/external-rules";
import { getConfig } from "@/lib/server/envConf";
import type { UUID } from "node:crypto";
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler";
import type { ImportedRule } from "@/lib/schema/import-rule";


export async function getExternalRule(searchParams: URLSearchParams){
  return requester.get<ExternalRule>(`${getConfig().RULE_SERVICE}/api/v1/rule`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function getImportedRule(eRuleId: UUID){
  return requester.get<ImportedRule[]>(`${getConfig().API_URL}/rules/external/${eRuleId}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editImportedRule(request: ExternalRuleRequest, eRuleId: UUID) {
  return requester.post(`${getConfig().API_URL}/rules/external/${eRuleId}`, {json: request}).json().then(transformApiResponse).catch(apiExceptionHandler)
}