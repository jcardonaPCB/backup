import type { ApiResponse } from './handler/api-exception-handler'

export function unwrapApiResponse<T>(res: ApiResponse<T>): T{
  if(!res.ok){
    throw res.error
  }
  return res.data
}

export async function unwrapApiResponsePromise<T>(prom: Promise<ApiResponse<T>>): Promise<T> | never{
  const res = await prom
  if(!res.ok){
    throw res.error
  }
  return res.data
}