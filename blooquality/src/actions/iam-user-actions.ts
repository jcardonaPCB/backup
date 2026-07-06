'use server'

import { getConfig } from "@/lib/server/envConf"
import ky from "ky"
import type { BlooUser } from "@/lib/schema/extra/user"
import { auth } from "@/auth"

const MAX_USER_RESULT = 5

let access_token = ""
let expiresAt = 0

type TokenResponse = {
  access_token: string,
  expires_in: number
}

async function getToken() {
  const now = Date.now()
  const body = new URLSearchParams({
    grant_type: 'client_credentials',
    client_id: getConfig().AUTH_KEYCLOAK_ID,
    client_secret: getConfig().AUTH_KEYCLOAK_SECRET
  })

  if (!access_token || now > expiresAt) {
    const response: TokenResponse = await ky
      .post(`${getConfig().AUTH_KEYCLOAK_ISSUER}/protocol/openid-connect/token`, { headers: { "Content-Type": "application/x-www-form-urlencoded" }, body }).json()
    access_token = response.access_token
    expiresAt = now + (response.expires_in - 5) * 1000
  }

  return access_token
}


export async function getUsers(username: string) {
  const org = (await auth())?.user?.orgId
  const userId = (await auth())?.user?.id
  const url = new URL(getConfig().AUTH_KEYCLOAK_ISSUER)
  const realm = url.pathname.split('/')[2]
  const reqUrl = new URL(`${url.origin}/admin/realms/${realm}/organizations/${org}/members`)
  reqUrl.searchParams.set('search', username)
  reqUrl.searchParams.set('max', `${MAX_USER_RESULT}`)
  //reqUrl.searchParams.set('briefRepresentation', "true")

  const response = await ky.get<BlooUser[]>(reqUrl, { headers: { Authorization: `Bearer ${await getToken()}` } }).json()
  return response.filter(u => u.id !== userId)
}

// TODO implement
// async function checkRole({id}: {id: string}){}