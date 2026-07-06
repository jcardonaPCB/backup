import type { SourceFieldStatus } from '@/lib/schema/enums';
import type { SourceField, SourceFieldRelations } from '@/lib/schema/parametization/source-field';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';
import { SourceFieldStatusLabels } from '@/constants/enums';

const labels: Labels<SourceFieldRelations> = {
  id: 'ID',
  createdAt: 'Creado el',
  updatedAt: 'Actualizado en',
  friendlyName: 'Nombre amigable',
  internalType: 'Tipo técnico',
  name: 'Nombre',
  source: 'Fuente',
  status: 'Estado',
  type: 'Tipo'
}
export function DetailSourceField({
  sourceField,
}: { sourceField: SourceFieldRelations }) {
  // @ts-ignore check later
  const {source, type, informationAsset, ...rest} = sourceField
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<SourceField>
          key={key}
          k={key as keyof SourceField}
          label={labels[key as keyof SourceField]}
          value={key === 'status' ? SourceFieldStatusLabels[value as SourceFieldStatus]: value}
        />
      ))}
    </div>
  );
}
