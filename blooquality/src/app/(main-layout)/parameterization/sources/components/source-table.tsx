'use client';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import type { SourceFilters, SourceRelations } from '@/lib/schema/parametization/source';
import type { ColumnDef } from '@tanstack/react-table';
import { AddSource } from './add-source';
import { DetailSource } from './detail-source';
import { FiltersSource } from './filters-source';
import { deleteSource, getSources } from '../actions/source-actions';

const columns: ColumnDef<SourceRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },

  {
    accessorKey: 'sourceTable',
    header: 'Tabla de origen',
  },  
];
export function SourceTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable<SourceRelations, SourceFilters>
      className={className}
      addData={(props) => <AddSource {...props} />}
      columns={columns}
      addMessage="Agregar fuente"
      dataKey="sources"
      deleteMessage={s => `Confirma que deseas eliminar la fuente: ${s.name}. Se eliminarán TODOS los elementos asociados`}
      fetchFn={getSources}
      deleteFn={deleteSource}
      editMessage={s => `Editando la fuente ${s.name}`}
      detailComponent={s => <DetailSource source={s}/>}
      filterComponent={props => <FiltersSource {...props}/>}
    />
  );
}
