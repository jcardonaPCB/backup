import { JobsTable } from "./job-table";
import clsx from "clsx";
import { JobFormDialog } from "./job-form";

export type RunType = 'DIAGNOSIS' | 'REMEDIATION' | 'PROFILING'

export function JobRunner({ run, className }: { run: RunType } & React.ComponentPropsWithoutRef<'div'>) {

  return (
    <div className={clsx("w-full h-full flex flex-col gap-2", className)}>
      <h1 className="mx-auto font-bold text-2xl">Ejecutar {run === 'PROFILING' ? 'Perfilado' : run === 'DIAGNOSIS' ? 'Diagnóstico' : 'Remediación'}</h1>
      <JobFormDialog run={run}/>
      <JobsTable run={run} />
    </div>
  )

}