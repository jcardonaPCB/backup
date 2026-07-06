import { auth, signOut } from "@/auth";
import ky from "ky";

export const requester = ky.extend({
  timeout: 15000,
  hooks: {
    beforeRequest: [
      async req => {
        const session = await auth()
        req.headers.set('Authorization', `Bearer ${session?.jwt}`)
      }
    ],
    afterResponse: [
      async (_req, _opts, res) => {
        if (res.status === 401) {
          await signOut({ redirect: true, redirectTo: "/" });
        }
      }
    ]
  }
})