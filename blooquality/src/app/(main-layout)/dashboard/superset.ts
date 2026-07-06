'use server'
import { auth } from "@/auth";
import type { Subsidiary } from "@/lib/schema/parametization/subsidiary";
import { ROLES } from "@/lib/schema/roles";
import type { PaginatedResult } from "@/lib/schema/types";
import { getConfig } from "@/lib/server/envConf";
import { requester } from "@/lib/utils/requester";
import ky from "ky";
import { LRUCache } from "lru-cache";

type KResponse = {
  access_token: string,
  token_type: string,
  expires_in: number
}

const cache = new LRUCache<string, string>({
  max: 50, // store up to 50 tokens,
  ttl: 60 * 1000,
  ttlAutopurge: true
});


async function getTokens(): Promise<string> {
  const cached = cache.get("kc_token")
  if (cached)
    return cached
  const body = new URLSearchParams()
  body.set("client_id", getConfig().BLOO_USER)
  body.set("client_secret", getConfig().BLOO_PASS)
  body.set("grant_type", "client_credentials")

  const res = await ky.post<KResponse>(`${getConfig().BLOO_IAM}/protocol/openid-connect/token`, {
    body
  }).json()
  cache.set("kc_token", res.access_token, {ttl: (res.expires_in ?? 60) * 1000})
  return res.access_token
}

export async function fetchSupersetToken(dashboardId: string) {
  const cached = cache.get(dashboardId)
  if (cached)
    return cached
  const session = await auth()
  const username = session?.user?.name
  let rls: any
  if(session?.user?.roles.includes(ROLES.ADMIN)){
    rls = []
  }else{
    const sIds = await fetchSubsidiaries()
    rls = [
      {
        clause: `subsidiary_id IN (${sIds.join(',')})`
      }
    ]
  }
  const body = {
    resources: [{ type: 'dashboard', id: dashboardId }],
    user: { username },
    rls
  }
  const access_token = await getTokens()
  const resp = await ky.post<{ token: string }>(`${getConfig().SUPERSET_DOMAIN}/api/v1/security/guest_token/`, {
    headers: {
      Authorization: `Bearer ${access_token}`,
    },
    json: body
  }).json()
  cache.set(dashboardId, resp.token, {ttl: 4000}) // Superset seems to give 5 mins ttl so 4 just in case

  return resp.token
}


export async function fetchSubsidiaries(): Promise<number[]> {
  const res = await requester.get<PaginatedResult<Subsidiary>>(`${getConfig().API_URL}/subsidiary`).json()
  if(res.data.length === 0)
    throw new Error("User dont have subsidiaries and is not an admin")
  return res.data.map(s => s.id)
}