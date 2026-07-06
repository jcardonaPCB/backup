import { SourceFieldTable } from "./components/source-fields-table";

export const metadata = {
  title: 'Campos fuente'
}
export default async function Page() {
  return (
    <SourceFieldTable className='pb-10 px-6 h-full'/>
  );
}
