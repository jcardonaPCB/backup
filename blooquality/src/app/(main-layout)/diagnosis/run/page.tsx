import type { Metadata } from 'next';
import { JobRunner } from '../../_run/components/run-job';

export const metadata: Metadata = {
  title: 'Diagnóstico',
}
export default async function Page(){
  return (
    <JobRunner run={'DIAGNOSIS'} className='pb-10 md:px-12 px-2 h-full'/>
  )
}