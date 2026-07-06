import type { Glossary, GlossaryRelations } from '@/lib/schema/data/glossary';
import type { SourceField } from '@/lib/schema/parametization/source-field';
import { EntityRelations } from '@/components/shared/entity-detail/entity-relations';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';

const labels: Labels<Glossary> = {
  createdAt: 'Creado en',
  updatedAt: 'Actualizado el',
  id: 'ID',
  name: 'Nombre',
  description: 'Significado/Descripción'
};

export function DetailGlossary({
  glossary,
}: { glossary: GlossaryRelations }) {
  const { sourceFields, description, ...rest} = glossary
  return (
    <div className="grid md:grid-cols-2 grid-cols-1 gap-3 justify-center w-full">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<Glossary> key={key} k={key as keyof Glossary} label={labels[key as keyof Glossary]} value={value}/>
      ))}
      <NormalLabel className='md:grid-cols-2 grid-cols-1' k={''} label='Significado' value={description}/>
      <EntityRelations<SourceField> values={sourceFields} label={'Campos fuente'} labelKey={'name'} className='md:col-span-2 flex flex-col gap-2'/>
    </div>
  );
}