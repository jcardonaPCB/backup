'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import type{ FieldType } from '@/lib/schema/parametization/field-type';
import { AddFieldType } from './add-field-type';
import { DetailFieldType } from './field-type-details';
import { deleteFieldType, getFieldType } from '../actions/field-type-actions';

const columns: ColumnDef<FieldType>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorFn: r => (new Date(r.createdAt)).toLocaleString(),
    header: 'Creado en',
  },
  {
    accessorFn: r => (new Date(r.updatedAt)).toLocaleString(),
    header: 'Actualizado el',
  },
];
export function FieldTypeTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable
      className={className}
      addData={(props)=> <AddFieldType {...props} />}
      columns={columns}
      addMessage='Agregar tipo de campo'
      dataKey='field-type'
      deleteMessage= { f => `Confirma que deseas eliminar el tipo de campo con nombre ${f.name}`}
      fetchFn={getFieldType}
      deleteFn={deleteFieldType}
      editMessage={f => `Editando el tipo de campo ${f.name}`}
      detailComponent={f => <DetailFieldType fieldType={f}/>}
    />
  )
}
