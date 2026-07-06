import type { BlooUser } from '@/lib/schema/extra/user';
import type {
  Subsidiary,
  SubsidiaryRelations,
} from '@/lib/schema/parametization/subsidiary';
import { EntityRelations } from '@/components/shared/entity-detail/entity-relations';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';

const labels: Labels<Subsidiary> = {
  contact: 'Contacto',
  createdAt: 'Creado en',
  updatedAt: 'Actualizado el',
  id: 'ID',
  name: 'Nombre',
  nit: 'NIT',
};

export function DetailSubsidiary({
  subsidiary,
}: { subsidiary: SubsidiaryRelations }) {
  const { users, ...rest } = subsidiary;
  return (
    <div className="grid md:grid-cols-2 grid-cols-1 gap-3 justify-center w-full">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<Subsidiary> key={key} k={key as keyof Subsidiary} label={labels[key as keyof Subsidiary]} value={value}/>
      ))}
      <EntityRelations<BlooUser> values={users} label={'Usuarios'} labelKey={'username'} className='md:col-span-2 flex flex-col gap-2'/>
    </div>
  );
}