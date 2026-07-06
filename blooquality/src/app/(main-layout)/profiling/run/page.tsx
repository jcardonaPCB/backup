import { JobRunner } from "../../_run/components/run-job"

export const metadata = {
  title: "Perfilado"
}

export default async function Page(){
  return (
    <JobRunner run={'PROFILING'} className='pb-10 md:px-12 px-2 h-full'/>
  )
}