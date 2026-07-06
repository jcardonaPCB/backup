import type { FindingRun } from '@/lib/schema/diagnosis/finding'
import { RuleDimensionLabels } from '@/constants/enums'
import { NormalLabel } from '@/components/shared/entity-detail/normal-label'

export function DetailFindingRun({ finding }: { finding: FindingRun }) {
  const fmt = new Intl.DateTimeFormat('es-CO', { dateStyle: 'long', timeStyle: 'medium' })
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
      <NormalLabel k="" label="Regla" value={finding.ruleName ?? String(finding.ruleId ?? '—')} />
      <NormalLabel k="" label="Dimensión" value={finding.ruleDimension ? RuleDimensionLabels[finding.ruleDimension] : '—'} />
      <NormalLabel k="" label="Campo" value={finding.sourceFieldFriendlyName ?? finding.columnName} />
      <NormalLabel k="" label="Fuente" value={finding.sourceName} />
      <NormalLabel k="" label="Fecha de ejecución" value={finding.executionDate ? fmt.format(new Date(finding.executionDate)) : '—'} />
      <NormalLabel k="" label="Resultado" value={finding.outcome} />
      <NormalLabel k="" label="Hallazgo" value={finding.findingDescription} />
      <NormalLabel k="" label="Severidad" value={finding.severityLevel} />
      <NormalLabel k="" label="Registros evaluados" value={String(finding.rowCount)} />
      <NormalLabel k="" label="Registros fallidos" value={String(finding.failedCount)} />
      <NormalLabel k="" label="Registros inválidos" value={String(finding.invalidCount)} />
      <NormalLabel k="" label="Advertencias" value={String(finding.warningCount)} />
      <NormalLabel k="" label="% fallidos" value={`${finding.failedPercent?.toFixed(1) ?? 0}%`} />
      <NormalLabel k="" label="Run ID" value={finding.runId} />
    </div>
  )
}
