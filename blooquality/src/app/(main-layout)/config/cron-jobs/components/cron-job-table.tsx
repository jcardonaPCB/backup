'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import type { CronJobRelations } from '@/lib/schema/config/cron-job';
import { ExecuteCronJob } from './execute-cron-job';
import { AddCronJob } from './add-cron-job';
import { CronJobFrequencyLabels, CronJobTypeLabels } from '@/constants/enums';
import { deleteCronJob, getCronJobs } from '../actions/cron-job-actions';

const columns: ColumnDef<CronJobRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorFn: r => CronJobFrequencyLabels[r.frequency],
    header: 'Frecuencia',
  },
  {
    accessorFn: r => CronJobTypeLabels[r.type],
    header: 'Tipo',
  },
  {
    accessorFn: r => r.informationAsset.name,
    header: 'Activo de información',
  },
  {
    header: 'Ejecutar',
    cell: ({row}) => {
      return (
        <ExecuteCronJob cronJob={row.original}/>
      )
    }
  }
];
export function CronJobTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable
      className={className}
      addData={(props) => <AddCronJob {...props} />}
      columns={columns}
      addMessage='Agregar procedimiento automatizado'
      deleteMessage={s => `Confirma que deseas eliminar el procedimiento automatizado: ${s.id}`}
      editMessage={s => `Editando el procedimiento automatizado: ${s.id}`}
      dataKey='cron-jobs'
      fetchFn={getCronJobs}
      deleteFn={deleteCronJob}
    />
  )
}
