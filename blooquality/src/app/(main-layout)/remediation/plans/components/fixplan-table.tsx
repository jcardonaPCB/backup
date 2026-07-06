'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import { DetailFixPlan } from './detail-fix-plan';
import type { FixPlanRelations } from '@/lib/schema/plans/fix-plans';
import { AddFixPlan } from './add-fix-plan';
import { FixPlanActionLabels, FixPlanPriorityLabels, FixPlanStatusLabels } from '@/constants/enums';
import { AdvanceFixPlan } from './advance-fix-plan';
import { deletePlan, getPlans } from '../actions/plan-actions';

const columns: ColumnDef<FixPlanRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorFn: r => FixPlanActionLabels[r.actionType],
    header: 'Tipo de acción',
  },
  {
    accessorFn: r => FixPlanPriorityLabels[r.priority],
    header: 'Prioridad',
  },
  {
    accessorFn: r => FixPlanStatusLabels[r.status],
    header: 'Estado',
  },
  {
    accessorFn: r => r.finding.name,
    header: 'Hallazgo'
  },
  {
    accessorFn: r => r.fixRule.name,
    header: 'Regla de remediación'
  },
  {
    header: 'Avanzar fase',
    cell: r => <AdvanceFixPlan fixplan={r.row.original}/> 
  }
];
export function FixPlanTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable
      className={className}
      addData={(props) => <AddFixPlan {...props} />}
      columns={columns}
      addMessage='Agregar plan de mejora'
      dataKey='fix-plan'
      fetchFn={getPlans}
      deleteFn={deletePlan}
      deleteMessage={s => `Confirma que deseas eliminar el plan de mejora: ${s.id}`}
      editMessage={s => `Editando el plan de mejora: ${s.id}`}
      detailComponent={p => <DetailFixPlan fixplan={p}/>}
    />
  )
}
