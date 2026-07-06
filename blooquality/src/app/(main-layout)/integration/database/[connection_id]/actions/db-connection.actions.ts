"use server"

import { transformApiResponse, apiExceptionHandler } from "@/lib/handler/api-exception-handler";
import { getConfig } from "@/lib/server/envConf";
import { requester } from "@/lib/utils/requester";

type DisconnectDatabaseResponse = {
  status: string;
  message: string;
}

const API_URL = getConfig().API_URL;

export async function disconnectDatabase(connection_id: string) {
  return requester.delete(`${API_URL}/catalog/connections/${connection_id}`)
    .json<DisconnectDatabaseResponse>().then(transformApiResponse).catch(apiExceptionHandler)
}