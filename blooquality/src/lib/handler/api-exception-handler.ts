'use server'
import { HTTPError } from "ky";
import { logger } from "../utils/logger";
import type { ApiException } from "../schema/api-types";

export type ApiResponse<T = unknown> = | {
  ok: true
  data: T
} | { ok: false; error: ApiException }

export async function transformApiResponse<T>(data: T): Promise<ApiResponse<T>> {
  return {
    ok: true,
    data
  }
}

export async function apiExceptionHandler<T = never>(err: Error): Promise<ApiResponse<T>> {
  if (err instanceof HTTPError) {
    if (err.response.status >= 500) {
      logger.error(err, "Error response from api")
      return {
        ok: false,
        error: {
          code: "UNKNOWN_ERROR",
          message: "Error desconocido",
          status: 500
        }
      }

    }
    if (err.response.status === 404) {
      // 404 doesnt return a body
      return {
        ok: false,
        error: {
          code: "NOT_FOUND",
          message: "No encontrado",
          status: 404
        }
      }
    }
    let responseErr: ApiException
    try {
      responseErr = await err.response.json()
    }
    catch (e) {
      logger.error(e, "Error trying to deserialize error from API")
      logger.error(err.response.status, "Status error response")
      return {
        ok: false,
        error: {
          code: "UNKNOWN_ERROR",
          message: "Error desconocido",
          status: 500
        }
      }
    }
    return {
      ok: false,
      error: {
        code: responseErr.code || "UNKNOWN_ERROR",
        message: responseErr.message || "",
        status: responseErr.status || 500
      }
    }

  } else {
    logger.error(err, "Non HTTP error when trying to make an api request")

    return {
      ok: false,
      error: {
        code: "UNKNOWN_ERROR",
        message: "Error desconocido",
        status: 500
      }
    }
  }
}