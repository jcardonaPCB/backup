'use client'

import { CrudTable } from "@/components/shared/crud-table/crud-table"
import type { ColumnDef } from "@tanstack/react-table";
import type { FindingRun, FindingRunsFilters } from "@/lib/schema/diagnosis/finding";
import { RuleDimensionLabels } from "@/constants/enums";
import { FiltersFindingRun } from "./filters-finding-run";
import { DetailFindingRun } from "./detail-finding";
import { getFindingRuns } from "../actions/findings-actions";

const fmt = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium', timeStyle: 'short' })

const columns: ColumnDef<FindingRun>[] = [
  {
    accessorFn: r => r.ruleName ?? r.ruleId ?? '—',
    header: "Regla",
  },
  {
    accessorFn: r => r.sourceFieldFriendlyName ?? r.columnName,
    header: "Campo",
  },
  {
    accessorFn: r => r.ruleDimension ? RuleDimensionLabels[r.ruleDimension] : '—',
    header: "Dimensión",
  },
  {
    accessorFn: r => r.executionDate ? fmt.format(new Date(r.executionDate)) : '—',
    header: "Fecha de ejecución",
  },
  {
    accessorKey: 'findingDescription',
    header: "Hallazgo",
  },
  {
    accessorKey: 'severityLevel',
    header: "Severidad",
  },
];

export function FindingsTable({ className }: React.ComponentProps<'div'>) {
  return (
    <CrudTable<FindingRun, FindingRunsFilters>
      className={className}
      columns={columns}
      dataKey="findingRuns"
      fetchFn={getFindingRuns}
      allow={{ create: false, edit: false, delete: false }}
      detailComponent={prop => <DetailFindingRun finding={prop} />}
      detailMessage="Detalle del hallazgo"
      filterComponent={(props) => <FiltersFindingRun {...props} />}
    />
  )
}
