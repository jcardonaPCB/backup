import { NextResponse } from 'next/server';
import { ROLES } from '@/lib/schema/roles';
import type { MiddlewareFactory } from './chain';

const protectedRoutes: Record<string, string[]> = {
  '/parameterization/subsidiaries':[ROLES.ADMIN],
  '/parameterization/sources':[ROLES.ADMIN],
  '/parameterization': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
  '/rules': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
  '/diagnosis': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
  '/plans': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
  '/remediation': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
  '/config': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
  '/apis': [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
};

export const withRBAC: MiddlewareFactory = next => {
  return async (req, event) => {
    //@ts-expect-error
    const session = req.auth;
    const path = new URL(req.url).pathname;
    for (const [route, allowedRoles] of Object.entries(protectedRoutes)) {
      if (
        path.startsWith(route) &&
        !allowedRoles.some((r) => session.user?.roles.includes(r))
      ) {
        return NextResponse.redirect(new URL('/', req.url));
      }
    }
    return next(req, event);
  };
}
