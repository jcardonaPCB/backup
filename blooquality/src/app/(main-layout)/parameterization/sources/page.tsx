import { SourceTable } from "./components/source-table";

export const metadata = {
  title: 'Fuentes'
}
export default async function Page() {
  return (
    <SourceTable className='pb-10 px-12 h-full'/>
  );
}
