import { RuleTypeTable } from "./components/rule-type-table";

export const metadata = {
  title: 'Tipos/categorias de reglas',
};
export default async function RuleTypePage() {
  return (
    <RuleTypeTable className='pb-10 px-12 h-full'/>
  );
}
