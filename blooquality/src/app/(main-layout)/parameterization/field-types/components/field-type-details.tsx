import type { FieldType } from "@/lib/schema/parametization/field-type";
import { NormalLabel } from "@/components/shared/entity-detail/normal-label";
const labels: Labels<FieldType> = {
  createdAt:'Creado el',
  id: 'ID',
  name: 'Nombre',
  updatedAt: 'Actualizado el'
}
export function DetailFieldType({ fieldType }: { fieldType: FieldType }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
      {Object.entries(fieldType).map(([key, value]) => (
        <NormalLabel<FieldType> key={key} k={key as keyof FieldType} label={labels[key as keyof FieldType]} value={value}/>
      ))}
    </div>
  );
}
