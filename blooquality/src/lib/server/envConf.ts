import 'server-only'

import { z } from "zod"
import { logger } from "@/lib/utils/logger"

const envSchema = z.object({
  AUTH_SECRET: z.string(),
  AUTH_URL: z.string().url(),
  AUTH_KEYCLOAK_ID: z.string(),
  AUTH_KEYCLOAK_SECRET: z.string(),
  AUTH_KEYCLOAK_ISSUER: z.string().url(),
  API_URL: z.string().url(),
  RULE_SERVICE: z.string().url(),
  ETCD_HOST: z.string(),
  ETCD_USER: z.string().optional(),
  ETCD_PASS: z.string().optional(),
  SUPERSET_DOMAIN: z.string().url().default('https://dashboards.blootech.co'),
  BLOO_IAM: z.string().url(),
  BLOO_USER: z.string().default('blooquality'),
  BLOO_PASS: z.string(),
})

function validateEnv() {
  const result = envSchema.safeParse(process.env)
  if (!result.success) {
    logger.error(result.error.format(), "❌ Invalid environment variables")
    process.exit(1)
  }
  return result.data
}

let _config: ReturnType<typeof validateEnv> | null = null

export function getConfig() {
  if (isBuildTime()) return process.env as any;
  if (!_config) _config = validateEnv()
  return _config
}


// I HATE NEXTJS
function isBuildTime() {
  return (
    process.env.npm_lifecycle_event === "build" ||
    process.env.BUILD === "true" ||
    process.env.NEXT_PHASE === "phase-production-build"
  );
}