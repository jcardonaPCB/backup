import { auth, signOut } from '@/auth';
import type { MiddlewareFactory } from './chain';
import { NextResponse } from 'next/server';

const signInPath = '/signin'
export const withAuth: MiddlewareFactory = (next) => {
  return async (req, event) => {
    const session = await auth();
    if (!session) {
      if (req.nextUrl.pathname !== signInPath) {
        // Redirect to signin page by default if not authorized, implemented by inspecting internal authjs src
        const signInUrl = req.nextUrl.clone();
        signInUrl.pathname = signInPath;
        signInUrl.searchParams.set('callbackUrl', req.nextUrl.href);
        await signOut({redirect: false})
        return NextResponse.redirect(signInUrl);
      }
    }
    return next(Object.assign(req, {auth: session}), event);
  };
};
