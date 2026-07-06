'use client'

import { CrudTable } from "@/components/shared/crud-table/crud-table"
import type { ColumnDef } from "@tanstack/react-table";
import type { ExternalRule } from "@/lib/schema/external-rules";
import { getExternalRule } from "../actions/external-rule";
import { EditExternalRule } from "./edit-external-rule";

const columns: ColumnDef<ExternalRule>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorFn: r => r.type === 'DIAGNOSIS' ? 'Diagnóstico': 'Remediación',
    header: 'Tipo'
  }
];
export function ExternalRuleTable({className}: React.ComponentProps<'div'>){
  return (
    <CrudTable<ExternalRule, unknown>
      className={className}
      columns={columns}
      dataKey="imported-rules"
      fetchFn={getExternalRule}
      allow={{create: false, delete: false, edit: true}}
      editMessage={s => `Añadiendo tus campos a la regla: ${s.name}`}
      addData={(props)=> <EditExternalRule importedRule={props.data as ExternalRule}/>}
    />
  )
}
