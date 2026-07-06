import type {
  FixPlan,
  FixPlanRelations,
} from '@/lib/schema/plans/fix-plans';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';

const labels: Labels<FixPlan> = {
  createdAt: 'Creado en',
  updatedAt: 'Actualizado el',
  id: 'ID',
  actionType: 'Acción',
  comments: 'Comentarios',
  priority: 'Prioridad',
  qualityManager: 'Responsable calidad',
  status: 'Estado',
};

export function DetailFixPlan({ fixplan }: { fixplan: FixPlanRelations }) {
  const { fixRule, finding, ...rest } = fixplan;
  return (
    <div className="grid md:grid-cols-2 grid-cols-1 gap-3 justify-center w-full">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<FixPlan>
          key={key}
          k={key as keyof FixPlan}
          label={labels[key as keyof FixPlan]}
          value={value}
        />
      ))}
      <NormalLabel
        k={''}
        label='Regla'
        value={fixRule.name}
      />
      <NormalLabel
        k={''}
        label={'Hallazgo'}
        value={finding.description}
      />
    </div>
  );
}
