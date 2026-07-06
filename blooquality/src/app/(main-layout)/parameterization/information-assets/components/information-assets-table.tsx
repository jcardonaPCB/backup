'use client';
import type { ColumnDef } from '@tanstack/react-table';
import { CrudTable } from '@/components/shared/crud-table/crud-table';
import type { InformationAssetFilters, InformationAssetRelations } from '@/lib/schema/parametization/information-asset';
import { AddInformationAsset } from './add-information-asset';
import {
  ClassificationLabels,
  ConfidentialityLabels,
  IntegrityLabels,
  UpdateFrequencyLabels,
} from '@/constants/enums';
import { DetailInformationAsset } from './detail-information-asset';
import { FiltersInformationAsset } from './filters-information-asset';
import { deleteInformationAsset, getInformationAssets } from '../actions/information-assets-actions';

const columns: ColumnDef<InformationAssetRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorFn: (r) => ClassificationLabels[r.classificationType],
    header: 'Tipo de clasificación',
  },
  {
    accessorFn: (r) => ConfidentialityLabels[r.confidentiality],
    header: 'Confidencialidad',
  },
  {
    accessorKey: 'custodian',
    header: 'Encargado',
  },
  {
    accessorFn: (r) => IntegrityLabels[r.integrity],
    header: 'Integridad',
  },
  {
    accessorKey: 'dependency',
    header: 'Area',
  },
  {
    accessorFn: (r) => UpdateFrequencyLabels[r.updateFrequency],
    header: 'Frecuencia de actualización',
  },
];
export function InformationAssetsTable({
  className,
}: React.ComponentProps<'div'>) {
  return (
    <CrudTable<InformationAssetRelations, InformationAssetFilters>
      className={className}
      addData={(props) => <AddInformationAsset {...props} />}
      columns={columns}
      addMessage="Agregar activo de información"
      dataKey="information-assets"
      deleteMessage={(i) =>
        `Confirma que desas borrar el activo de información con nombre ${i.name}`
      }
      fetchFn={getInformationAssets}
      deleteFn={deleteInformationAsset}
      editMessage={(f) => `Editando activo de información ${f.name}`}
      detailComponent={(f) => <DetailInformationAsset informationAsset={f} />}
      filterComponent={props => <FiltersInformationAsset {...props}/>}
    />
  );
}
