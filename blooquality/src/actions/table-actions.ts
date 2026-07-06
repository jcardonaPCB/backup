'use server'

import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"

export async function getAvailableTables() {
  return requester.get<string[]>(`${getConfig().API_URL}/tables`).json()
}