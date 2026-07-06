import { InformationAssetsTable } from "./components/information-assets-table";

export const metadata = {
  title: 'Activos de información'
}

export default async function Page() {
  return (
    <InformationAssetsTable className='pb-10 px-12 w-full h-full'/>
  )
}