'use client'

import { CrudTable } from "@/components/shared/crud-table/crud-table"
import { AddCompany } from "./add-company"
import type { CompanyFilters, SubsidiaryRelations } from "@/lib/schema/parametization/subsidiary";
import type { ColumnDef } from "@tanstack/react-table";
import { DetailSubsidiary } from "./detail-company";
import { FiltersCompany } from "./filters-company";
import { deleteSubsidiary, getSubsidiaries } from "../actions/subsidiary-actions";

const columns: ColumnDef<SubsidiaryRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorKey: 'nit',
    header: 'NIT',
  },
  {
    accessorKey: 'contact',
    header: 'Contacto',
  },
];
export function CompanyTable({className}: React.ComponentProps<'div'>){
  return (
    <CrudTable<SubsidiaryRelations, CompanyFilters>
      className={className}
      addData={(props)=> <AddCompany {...props}/>}
      addMessage="Añadir filial"
      columns={columns}
      dataKey="companies"
      deleteMessage= {s => `Confirma que deseas eliminar la filial: '${s.name}'. Eliminar la filial remueve TODOS los elementos asociados`}
      editMessage= {s => `Editando la fifial: '${s.name}'`}
      fetchFn={getSubsidiaries}
      deleteFn={deleteSubsidiary}
      detailComponent={(subsidiary) => <DetailSubsidiary subsidiary={subsidiary}/>}
      detailMessage="Detalles de la filial"
      filterComponent={(props) => <FiltersCompany {...props}/>}
    />
  )
}
