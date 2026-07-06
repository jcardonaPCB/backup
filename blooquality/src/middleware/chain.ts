import { NextResponse, type NextMiddleware } from "next/server";

// REF: https://github.com/nextauthjs/next-auth/discussions/8961#discussioncomment-10041807
export type MiddlewareFactory = (middleware: NextMiddleware) => NextMiddleware;
export function chainMiddleware(
  functions: MiddlewareFactory[] = [],
  index = 0
): NextMiddleware {
  const current = functions[index]
  if (current) {
    const next = chainMiddleware(functions, index + 1)
    return current(next)
  }

  return async (request) => NextResponse.next({ request })
}