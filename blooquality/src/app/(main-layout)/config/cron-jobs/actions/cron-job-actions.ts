'use server'

import type { CreateCronJobRequest, CronJobRelations } from "@/lib/schema/config/cron-job"
import { requester } from "@/lib/utils/requester"
import { getConfig } from "@/lib/server/envConf"
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler"

export async function getCronJobs(searchParams: URLSearchParams) {
  return requester.get<CronJobRelations>(`${getConfig().API_URL}/cron-jobs`, {searchParams}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function createCronJob(req: CreateCronJobRequest) {
  return requester.post<CronJobRelations>(`${getConfig().API_URL}/cron-jobs`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function editCronJob(id: number, req: CreateCronJobRequest) {
  return  requester.put<CronJobRelations>(`${getConfig().API_URL}/cron-jobs/${id}`, {json: req}).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function deleteCronJob(id: number) {
  return requester.delete(`${getConfig().API_URL}/cron-jobs/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function executeCronJob(id: number) {
  return requester.patch<{message: string}>(`${getConfig().API_URL}/cron-jobs/${id}`).json().then(transformApiResponse).catch(apiExceptionHandler)
}