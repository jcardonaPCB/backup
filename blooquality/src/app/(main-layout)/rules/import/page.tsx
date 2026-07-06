import { ExternalRuleTable } from "./componentes/external-rule-table"

export const metadata = {
  title: 'Importar reglas'
}

export const dynamic = "force-dynamic";

export default function Page(){
  return (
    <ExternalRuleTable className='pb-10 px-12 h-full'/>
  )
}