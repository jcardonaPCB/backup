'use client'

import { CrudTable } from "@/components/shared/crud-table/crud-table"
import type { ColumnDef } from "@tanstack/react-table";
import type { RuleFilters, RuleRelations } from "@/lib/schema/rules/rule";
import { AddRule } from "./add-rule";
import { RuleDimensionLabels, RuleStatusLabels, RuleTypeLabels } from "@/constants/enums";
import { DetailRule } from "./detail-rule";
import { FiltersRule } from "./filter-rule";
import { deleteRule, getRules } from "../actions/rule-actions";

const columns: ColumnDef<RuleRelations>[] = [
  {
    accessorKey: 'id',
    header: 'ID',
  },
  {
    accessorKey: 'name',
    header: 'Nombre',
  },
  {
    accessorFn: r => RuleDimensionLabels[r.dimension],
    header: 'Dimensión',
  },
  {
    accessorFn: r => RuleTypeLabels[r.type],
    header: 'Tipo de regla',
  },
  {
    accessorFn: r => RuleStatusLabels[r.status],
    header: 'Estado',
  },
  {
    accessorFn: r => {
      switch(r.applicationType){
        case 'FIELD': return 'De Campo'
        case 'SOURCE': return 'De fuente'
        case 'PYTHON_FUN': return 'Función de python'
        case 'AI_FUN': return 'Función de IA'
        case 'AI_ENRICHMENT': return 'Enriquecimiento de IA'
      }
    },
    header: 'Aplicación'
  }
];
export function RuleTable({className}: React.ComponentProps<'div'>){
  return (
    <CrudTable<RuleRelations, RuleFilters>
      className={className}
      addData={(props)=> <AddRule {...props}/>}
      addMessage="Añadir regla"
      columns={columns}
      dataKey="rules"
      deleteMessage= {s => `Confirma que deseas eliminar la regla '${s.name}'`}
      editMessage= {s => `Editando la regla: '${s.name}'`}
      fetchFn={getRules}
      deleteFn={deleteRule}
      detailComponent={prop => <DetailRule rule={prop}/>}
      detailMessage="Detalles de la regla"
      filterComponent={(props) => <FiltersRule {...props}/>}
    />
  )
}
