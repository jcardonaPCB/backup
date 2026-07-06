import type{ UUID } from "node:crypto";

type RuleTypeEnum = 'DIAGNOSIS' | 'REMEDIATION'

export const externalRuleLabels: Record<string, string> = {
  id: "Id",
  name: "nombre",
  description: "Descripcción",
  expression: "Expressión",
  type: "Tipo"
}

export type ExternalRule = {
  id: UUID;
  name: string;
  description: string;
  expression: string;
  type: RuleTypeEnum;
}

export type ExternalRuleRequest = {
  sfIds: number[]
}