import { GlossaryTable } from "./components/glossary-table";

export const metadata = {
  title: 'Glosario de datos',
};
export default async function Page() {
  return (
    <GlossaryTable className='pb-10 px-12 h-full'/>
  );
}
