'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import type { SourceFieldFilters, SourceFieldRelations } from '@/lib/schema/parametization/source-field';
import { EditSourceField } from './edit-source-field';
import { cn } from '@/lib/utils';
import { DetailSourceField } from './detail-source-field';
import { useRef } from 'react';
import type { DataTableHandle } from '@/components/ui/data-table';
import { FiltersSourceField } from './filters-source-field';
import { getSourceFields } from '../actions/source-fields-actions';

const columns: ColumnDef<SourceFieldRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorFn: (r) => r.type?.name ?? '',
    header: 'Tipo',
  },
  {
    accessorKey: 'internalType',
    header: 'Tipo técnico',
  },
  {
    accessorFn: (r) => r.source.name,
    header: 'Fuente',
  },
  {
    accessorFn: (r) => r.source.sourceTable,
    header: 'Tabla de origen',
  }
];
export function SourceFieldTable({ className }: React.ComponentProps<'div'>) {
  const dataTableRef = useRef<DataTableHandle>(null);
  return (
    <div className={cn('flex flex-col gap-2', className)}>
      <CrudTable<SourceFieldRelations, SourceFieldFilters>
        addData={(props) => <EditSourceField {...props} />}
        columns={columns}
        dataKey="source-fields"
        fetchFn={getSourceFields}
        editMessage={(s) => `Editando el campo (fuente) con nombre ${s.name}`}
        allow={{ create: false, delete: false, edit: true }}
        detailComponent={(s) => <DetailSourceField sourceField={s} />}
        filterComponent={props => <FiltersSourceField {...props}/>}
        refData={dataTableRef} // TODO this is no longer used delete it 
      />
    </div>
  );
}
