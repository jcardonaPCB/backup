'use server'

import { transformApiResponse, apiExceptionHandler } from "@/lib/handler/api-exception-handler";
import { getConfig } from "@/lib/server/envConf";
import { requester } from "@/lib/utils/requester";

const API_URL = getConfig().API_URL;

export async function snapshot(connectionId: string, schema: string) {
  return requester
    .post(`${API_URL}/catalog/connections/${connectionId}/schemas/${schema}/snapshot`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function fieldTracking(connectionId: string, schema: string, table: string) {
  return requester
    .post(`${API_URL}/catalog/connections/${connectionId}/schemas/${schema}/tables/${table}/tracking`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function blooAudit(connectionId: string, schema: string) {
  return requester
    .get(`${API_URL}/catalog/connections/${connectionId}/schemas/${schema}/audit`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}
