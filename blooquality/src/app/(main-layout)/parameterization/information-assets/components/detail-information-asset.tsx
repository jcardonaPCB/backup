import type {
  ClassificationType,
  Confidentiality,
  Language,
  UpdateFrequency,
} from '@/lib/schema/enums';
import type {
  InformationAsset,
  InformationAssetRelations,
} from '@/lib/schema/parametization/information-asset';
import type { Source } from '@/lib/schema/parametization/source';
import { EntityRelations } from '@/components/shared/entity-detail/entity-relations';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';
import {
  ClassificationLabels,
  ConfidentialityLabels,
  LanguageLabels,
  UpdateFrequencyLabels,
} from '@/constants/enums';

const labels: Labels<InformationAsset> = {
  classificationType: 'Tipo de clasificación',
  confidentiality: 'Confidencialidad',
  createdAt: 'Creado el',
  custodian: 'Encargado',
  dependency: 'Dependencia/Area',
  format: 'Formato',
  id: 'ID',
  integrity: 'Integridad',
  language: 'Lenguaje',
  name: 'Nombre',
  updatedAt: 'Actualizado el',
  updateFrequency: 'Frecuencia de actualización',
};

const mapper = (k: keyof InformationAsset, value: any) => {
  switch (k) {
    case 'classificationType':
      return ClassificationLabels[value as ClassificationType];
    case 'confidentiality':
      return ConfidentialityLabels[value as Confidentiality];
    case 'integrity':
      return ConfidentialityLabels[value as Confidentiality];
    case 'language':
      return LanguageLabels[value as Language];
    case 'updateFrequency':
      return UpdateFrequencyLabels[value as UpdateFrequency];
    default:
      return value;
  }
};

export function DetailInformationAsset({
  informationAsset,
}: { informationAsset: InformationAssetRelations }) {
  const { sources, subsidiary, ...rest } = informationAsset;
  return (
    <div className="grid grid-cols-1  gap-2">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<InformationAsset>
          key={key}
          k={key as keyof InformationAsset}
          label={labels[key as keyof InformationAsset]}
          value={mapper(key as keyof InformationAsset, value)}
        />
      ))}
      <NormalLabel k={'name'} label={'Filial'} value={subsidiary.name} />
      <EntityRelations<Source>
        label="Filiales"
        labelKey={'name'}
        values={sources}
        className='md:col-span-2 flex flex-col gap-2'
      />
    </div>
  );
}
