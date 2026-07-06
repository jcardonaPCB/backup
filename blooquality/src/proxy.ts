import { withRBAC } from "./middleware/withRBAC"
import { withAuth } from "./middleware/withAuth";
import { chainMiddleware } from "./middleware/chain";
/**
 * Nextjs doesnt support multiple middleware out of the box, this is an easy solution for that.
 * this middlewares are different from the internal api middlewares and should not be mixed
 */
export default chainMiddleware([withAuth, withRBAC]);
export const config = {
  matcher: ["/((?!api/auth|_next/static|_next/image|favicon.ico|images|auth-error).*)"],
}