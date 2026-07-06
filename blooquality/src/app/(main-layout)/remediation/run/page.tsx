import { JobRunner } from "../../_run/components/run-job";

export const metadata = {
  title: 'Remediación'
}

export default async function Page(){
  return (
    <JobRunner run={'REMEDIATION'} className='pb-10 md:px-12 px-2 h-full'/>
  )
}