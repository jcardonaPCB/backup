import type {
  Source,
  SourceRelations,
} from '@/lib/schema/parametization/source';
import type { Subsidiary } from '@/lib/schema/parametization/subsidiary';
import { EntityRelations } from '@/components/shared/entity-detail/entity-relations';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';
import type { SourceField } from '@/lib/schema/parametization/source-field';
const labels: Labels<Source> = {
  id: 'ID',
  name: 'Nombre',
  sourceTable: 'Tabla fuente',
  createdAt: 'Creado en',
  updatedAt: 'Actualizado en',
};


export function DetailSource({ source }: { source: SourceRelations }) {
  const {subsidiary, sourceFields, ...rest} = source
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<Source> key={key} k={key as keyof Source} label={labels[key as keyof Source]} value={value}/>
      ))}
      <EntityRelations<SourceField> label='Campos' labelKey='name' values={sourceFields} className='md:col-span-2 flex flex-col gap-2'/>

      {
        subsidiary != null ?(
          <div className='contents'>
            <NormalLabel<Subsidiary> key={'name'} k='name' label={"Nombre de la filial"} value={subsidiary.name}/>
            <NormalLabel<Subsidiary> key={'nit'} k='nit' label={"NIT filial"} value={subsidiary.nit}/>
          </div> 
        )
        :
        <h2 className='md:col-span-2 w-full'>La fuente no tiene filial, es compartida</h2>
      }
    </div>
  );
}
