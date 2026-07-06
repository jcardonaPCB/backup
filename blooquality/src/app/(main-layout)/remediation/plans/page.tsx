import { FixPlanTable } from "./components/fixplan-table";

export const metadata = {
  title: 'Planes de mejora'
}
export default function Page(){
  return (
    <FixPlanTable className='pb-10 px-12 h-full'/>
  )
}