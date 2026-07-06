import { FieldTypeTable } from './components/field-type-table';

export const metadata = {
  title: 'Tipo de campo',
};
export default async function FieldTypePage() {
  return (
    <FieldTypeTable className='pb-10 px-12 h-full'/>
  );
}
