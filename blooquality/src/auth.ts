import NextAuth from 'next-auth';
import Keycloak from 'next-auth/providers/keycloak';
import 'next-auth/jwt';
import { logger } from './lib/utils/logger';
import type { Provider } from 'next-auth/providers';
import {
  extractJwtInfo,
  logoutRequest,
  refreshTokenRequest,
} from './app/(auth)/server/requests';
import { HTTPError } from 'ky';
import type { UUID } from 'node:crypto';

/**
 * UPDATE
 * the org claim from now on is like the structure:
 * org:{
 *   {ORG_NAME}:{
 *      id: {UUID}
 *   }
 * }
 * this is because the keycloak rest api requires the orgId when querying the members of the org so the mapper had to be edited
 */
const providers: Provider[] = [Keycloak];

export const providerMap = providers
  .map((provider) => {
    if (typeof provider === 'function') {
      const providerData = provider();
      return { id: providerData.id, name: providerData.name };
    } else {
      return { id: provider.id, name: provider.name };
    }
  })
  .filter((provider) => provider.id !== 'credentials');

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers,
  pages: {
    signIn: '/signin',
    error: '/auth-error',
  },
  callbacks: {
    async authorized({ auth }) {
      return !!auth;
    },
    async jwt({ token, account }) {
      //Based on authjs docs at 28/03/2025 this has to be done manual. But this is planned to be done by the library
      //REF: https://authjs.dev/guides/refresh-token-rotation
      if (account) {
        const {roles, org} = extractJwtInfo(account.access_token ?? '')
        return {
          ...token,
          access_token: account.access_token ?? '',
          expires_at: account.expires_at ?? 0,
          refresh_token: account.refresh_token ?? '',
          roles,
          orgName: org.name,
          orgId: org.id
        };
      } else if (Date.now() < token.expires_at * 1000) {
        //token still valid...
        return token;
      } else {
        try {
          const newTokens = await refreshTokenRequest(token.refresh_token);
          return {
            ...token,
            jwt: newTokens.id_token,
            access_token: newTokens.access_token,
            expires_at: Math.floor(Date.now() / 1000 + newTokens.expires_in),
            refresh_token: newTokens.refresh_token
              ? newTokens.refresh_token
              : token.refresh_token,
          };
        } catch (error) {
          if (error instanceof HTTPError && error.response.status === 400) {
            //Chances are that if the request returned 400 is because the session has expired
            logger.warn(`User session has expired`);
          } else {
            logger.error(error, `Error refreshing access token`);
          }
          return null;
        }
      }
    },
    async session({ session, token }) {
      session.user.roles = token.roles;
      session.user.orgId = token.orgId
      session.user.orgName = token.orgName
      session.jwt = token.access_token;
      return session;
    },
    //This is done even before the
    async signIn({ account }) {
      const {roles, org} = extractJwtInfo(account?.access_token ?? '');
      if (!roles.includes('user') || org.name === '') {
        return false;
      }
      return true;
    },
  },
  events: {
    // @ts-ignore type is okey, linter requites importing a .d.ts but avoid it
    async signOut({ token }) {
      if (token.refresh_token === undefined) {
        return;
      }
      await logoutRequest(token.refresh_token);
    },
  },
});

//Rewrite internal authjs types for custom purposes, so ts doesnt complain and throw compile errors
declare module 'next-auth' {
  interface Session {
    error?: 'RefreshTokenError';
    jwt: string;
  }

  interface User {
    roles: string[];
    orgName: string
    orgId: UUID
  }
}

declare module 'next-auth/jwt' {
  interface JWT {
    access_token: string;
    expires_at: number;
    refresh_token: string;
    error?: 'RefreshTokenError';
    roles: string[];
    orgName: string
    orgId: UUID
  }
}
