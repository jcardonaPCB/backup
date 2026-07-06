import { CompanyTable } from './components/company-table';

export const metadata = {
  title: 'Empresas'
}
export default async function Page() {
  return (
    <CompanyTable className='pb-10 md:px-12 px-2 h-full'/>
  );
}
