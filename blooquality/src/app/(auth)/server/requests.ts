import { logger } from "@/lib/utils/logger";
import type { UUID } from "node:crypto";
import { decodeJwt } from "jose";
import ky from "ky";
import 'server-only'

const params = {
  client_id: process.env.AUTH_KEYCLOAK_ID || "",
  client_secret: process.env.AUTH_KEYCLOAK_SECRET || "",
  grant_type: "refresh_token",
};

type RefreshTokenResponse = {
  access_token: string;
  expires_in: number;
  refresh_token?: string;
  id_token: string;
};

export const refreshTokenRequest = async (refresh_token: string) => {
  return ky.post<RefreshTokenResponse>(`${process.env.AUTH_KEYCLOAK_ISSUER}/protocol/openid-connect/token`, {
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    }, body: new URLSearchParams({
      refresh_token,
      ...params,
    })
  }).json()
};

export const logoutRequest = async (refresh_token: string) => {
  return ky.post(`${process.env.AUTH_KEYCLOAK_ISSUER}/protocol/openid-connect/logout`, {
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    }, body: new URLSearchParams({
      refresh_token,
      ...params,
    })
  }).json()
};

export type OrgType = {
    name: string
    id: UUID
  }
type CustomClaims = {
  roles: string[];
  org: OrgType
}
/**
 * The token here should be verified already for the authjs runtime...
 * @returns extract info required for the app, roles, org, etc
 */
export const extractJwtInfo = (token: string): CustomClaims => {
  const claims = decodeJwt(token)
  const resource_access = claims.resource_access as any
  const orgClaim = claims.org as OrgType
  if(orgClaim === undefined){
    logger.warn('User dont have an org')
    return {roles: [], org: {name: '', id: '' as UUID}}
  }

  if(resource_access === undefined){
    logger.warn('No roles present on access token') //Warn and not error due to not being a thread
    return {roles: [], org: {name: '', id: '' as UUID}}
  }
  const orgName = Object.keys(orgClaim)[0]
  //@ts-ignore
  const orgId = orgClaim[orgName].id
  const roles = resource_access[process.env.AUTH_KEYCLOAK_ID ?? '']?.roles ?? []
  return {roles, org: {name: orgName, id: orgId}}
}