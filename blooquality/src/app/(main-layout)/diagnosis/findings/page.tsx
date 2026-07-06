import { FindingsTable } from "./components/findings-table";
export const metadata = {
  title: 'Hallazgos'
}
export default async function Page() {
  return (
    <FindingsTable className='pb-10 px-12 h-full'/>
  )
}