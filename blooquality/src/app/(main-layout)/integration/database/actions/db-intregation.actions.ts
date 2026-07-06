'use server'

import { transformApiResponse, apiExceptionHandler } from "@/lib/handler/api-exception-handler";
import { getConfig } from "@/lib/server/envConf";
import { requester } from "@/lib/utils/requester";


type DatabaseConnectionRequest = {
  host: string;
  port: string;
  database: string;
  username: string;
  password: string;
  engine_type: string;
}

export type connectToDatabaseResponse = {
  status: string;
  connection_id: string;
  engine_type: string;
  database: string;
  expires_at: string;
}

const API_URL = getConfig().API_URL;

export async function connectToDatabase(request: DatabaseConnectionRequest) {
  return requester.post(`${API_URL}/catalog/connections`, {
    json: {
      operation_type: "connect",
      source: {
        ...request,
        schema_name: "tenant_data",
      },
    },
  }).json<connectToDatabaseResponse>().then(transformApiResponse).catch(apiExceptionHandler)
}