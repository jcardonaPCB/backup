'use server'

import { transformApiResponse, apiExceptionHandler } from "@/lib/handler/api-exception-handler";
import { getConfig } from "@/lib/server/envConf";
import { requester } from "@/lib/utils/requester";

const API_URL = getConfig().API_URL;

type ImportTableRequest = {
  connection_id: string;
  schema_name: string;
  source_table: string;
  target_table?: string;
  if_exists?: 'skip' | 'overwrite';
}

export async function importTable(request: ImportTableRequest) {
  return requester
    .post(`${API_URL}/catalog/imports`, { json: request })
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function getJobStatus(jobId: string) {
  return requester
    .get(`${API_URL}/catalog/imports/jobs/${jobId}`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function getRegistry() {
  return requester
    .get(`${API_URL}/catalog/registry`)
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}

export async function updateRegistryStatus(table: string, status: 'IMPORTED' | 'VIEWED') {
  return requester
    .patch(`${API_URL}/catalog/registry/${table}`, { json: { table, status } })
    .json()
    .then(transformApiResponse)
    .catch(apiExceptionHandler);
}
