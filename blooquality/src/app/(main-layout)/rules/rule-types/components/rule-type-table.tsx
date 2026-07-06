'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import { AddRuleType } from './add-rule-type';
import type { RuleType } from '@/lib/schema/rules/rule-type';
import { deleteRuleType, getRuleType } from '../actions/rule-type-actions';

const columns: ColumnDef<RuleType>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorKey: 'createdAt',
    header: 'Creado en',
  },
  {
    accessorKey: 'updatedAt',
    header: 'Actualizado el',
  },
];
export function RuleTypeTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable
      className={className}
      addData={(props) => <AddRuleType {...props} />}
      columns={columns}
      fetchFn={getRuleType}
      deleteFn={deleteRuleType}
      addMessage='Agregar tipo de regla'
      dataKey='rule-type'
    />
  )
}
