import { RuleTable } from "./components/rule-table";

export const metadata = {
  title: 'Reglas',
};
export default async function RuleTypePage() {
  return (
    <RuleTable className='pb-10 px-12 h-full'/>
  );
}
