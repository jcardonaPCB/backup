'use server'

import { transformApiResponse, apiExceptionHandler } from "@/lib/handler/api-exception-handler";
import { getConfig } from "@/lib/server/envConf";
import { requester } from "@/lib/utils/requester";

const API_URL = getConfig().API_URL;

export async function listSchemas(connectionId: string) {
  return requester
    .get(`${API_URL}/catalog/connections/${connectionId}/schemas`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function listTables(connectionId: string, schema: string) {
  return requester
    .get(`${API_URL}/catalog/connections/${connectionId}/schemas/${schema}/tables`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function previewTable(connectionId: string, schema: string, table: string, limit = 100) {
  return requester
    .get(`${API_URL}/catalog/connections/${connectionId}/schemas/${schema}/tables/${table}/preview`, {
      searchParams: { limit },
    })
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function fullScan(connectionId: string, schema: string, table: string) {
  return requester
    .get(`${API_URL}/catalog/connections/${connectionId}/schemas/${schema}/tables/${table}/scan`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}
