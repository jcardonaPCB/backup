import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { RunType } from "./run-job"
import { getJobs } from "../actions/proxy-request"


export async function JobsTable({ run, className }: { run: RunType } & React.ComponentProps<'div'>) {
  const res = await getJobs(run)
  if(!res.ok){
    throw res.error
  }
  const jobs = res.data
  return (
    <div className={className}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>
              ID
            </TableHead>
            <TableHead>
              Fecha de creación
            </TableHead>
            <TableHead>
              Estado
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {jobs.map(s => <TableRow key={s.sparkApplicationId}>
            <TableCell>{s.sparkApplicationId}</TableCell>
            <TableCell>{new Date(s.creationTimestamp).toLocaleDateString()} {new Date(s.creationTimestamp).toLocaleTimeString()}</TableCell>
            <TableCell>{s.state}</TableCell>
          </TableRow>)}
        </TableBody>
      </Table>
    </div>
  )
}
