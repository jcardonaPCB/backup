'use server'
import type { JobSubmitResponse } from "@/lib/schema/config/pyspark";
import { requester } from "@/lib/utils/requester";
import { getConfig } from "@/lib/server/envConf";
import type { RuleApplicationType, RuleTypeType } from "@/lib/schema/enums";
import type { UUID } from "node:crypto";
import type { RunType } from "../components/run-job";
import { apiExceptionHandler, transformApiResponse } from "@/lib/handler/api-exception-handler";

export type JobRequest = {
  sourceId: number
}

export type NotebookConfig = {
  rules: {
    id: number,
    expression: string,
    type: RuleTypeType,
    applicationType: RuleApplicationType,
  }[],
  imported: {
    id: UUID,
    expression: string,
    type: RuleTypeType
  }[],
  sources: {
    id: number,
    sourceTable: string,
    fields: {
      name: string,
      internalType: string,
      rules: number[],
      importedRules: UUID[]
    }[]
    rules: number[]
  }[]
}

export enum ApplicationStateType {
  COMPLETED, FAILED, SUBMISSION_FAILED, FAILING, INVALIDATING, RUNNING, PENDING_RERUN, SUBMITTED,
  SUCCEEDING, UNKNOWN
}


export type JobsStatus = {
  sparkApplicationId: string;
  creationTimestamp: string;
  state: ApplicationStateType;
}

export async function runJob(request: JobRequest, jobType: RunType){
  switch (jobType) {
    case 'PROFILING': {
      return await requester.post<JobSubmitResponse>(`${getConfig().API_URL}/jobs/profiling`, {
        json: request,
      }).json().then(transformApiResponse).catch(apiExceptionHandler)
    }

    case 'DIAGNOSIS':
    case 'REMEDIATION':{
      return await requester.post<JobSubmitResponse>(`${getConfig()
        .API_URL}/jobs/run-${jobType === 'REMEDIATION' ? 'rem' : 'diag'}`, { json: request }).json()
        .then(transformApiResponse).catch(apiExceptionHandler)
      
    }
  }
}


export async function getJobConfig(sourceId: number, jobType: RunType){
  return requester.get<NotebookConfig>(`${getConfig().API_URL}/jobs/preconfig`, {
    searchParams: {
      jobType,
      sourceId
    }
  }).json().then(transformApiResponse).catch(apiExceptionHandler)
}

export async function getJobs(jobType: RunType) {
  return await requester.get<JobsStatus[]>(`${getConfig().API_URL}/jobs`, {
    searchParams: {
      jobType
    }
  }).json().then(transformApiResponse).catch(apiExceptionHandler)
}