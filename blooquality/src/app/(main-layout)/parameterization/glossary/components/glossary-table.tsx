'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import type { GlossaryFilters, GlossaryRelations } from '@/lib/schema/data/glossary';
import { AddGlossary } from './add-glossary';
import { DetailGlossary } from './detail-glossary';
import { FiltersGlossary } from './filter-glossary';
import { deleteGlossary, getGlossary } from '../actions/glossary-actions';

const columns: ColumnDef<GlossaryRelations>[] = [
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
export function GlossaryTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable<GlossaryRelations, GlossaryFilters>
      className={className}
      addData={(props) => <AddGlossary {...props} />}
      columns={columns}
      addMessage='Agregar palabra al glosario'
      dataKey='glossary'
      fetchFn={getGlossary}
      deleteFn={deleteGlossary}
      deleteMessage={s => `Confirma que deseas borrar la palabra: ${s.name} del glosario`}
      editMessage={s => `Editando la palabra: ${s.name}`}
      detailComponent={p => <DetailGlossary glossary={p}/>}
      filterComponent={s => <FiltersGlossary {...s}/>}
    />
  )
}
