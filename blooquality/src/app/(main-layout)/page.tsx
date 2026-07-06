import { LucideCircleCheckBig, LucideDatabaseZap, LucideListChecks, LucideNotebookPen, LucideScanLine, type LucideIcon } from "lucide-react"
import Link from "next/link"
import Image from 'next/image'

export const metadata = {
  title: 'Inicio'
}
export default async function Page() {
  return (
    <div className="flex flex-col w-full h-full relative px-3">
      <Image
        src="/images/landing/c1.png"
        alt='none'
        width={700}
        height={150}
        className='absolute select-none top-0 right-0 translate-x-1/4 -translate-y-32 opacity-10'
      />

      <Image
        src="/images/landing/c1.png"
        alt='none'
        width={700}
        height={150}
        className='absolute select-none bottom-0 left-0 -translate-x-1/4 translate-y-48 rotate-90 opacity-10'
      />

      <div className="mx-10 space-y-10 mt-10">
        <div className="flex flex-col gap-2 self-start w-fit z-50 text-cyan-800 dark:text-accent-foreground">
          <h1 className="text-4xl font-bold">Bienvenido a BlooQuality</h1>
          <p className="text-xl">
            Optimiza, asegura y controla la calidad de tus datos en un solo lugar.
            <br/>
            Explora nuestras herramientas diseñadas para diagnosticar, auditar y mejorar la calidad de tu información de forma rápida e intuitiva.
            <br/>
            Selecciona una opción del menú para comenzar.
          </p>
        </div>
        <div className="flex flex-wrap gap-4 justify-center-safe bg-accent/80 py-4 rounded-2xl max-w-8xl z-999 relative shadow-2xs">

          <Nav href="/dashboard?type=catalog" icon={LucideDatabaseZap} label="Catálogo"/>
          <Nav href="/dashboard?type=glossary" icon={LucideNotebookPen} label="Glosario"/>
          <Nav href="/dashboard" icon={LucideScanLine} label="Perfilado"/>
          <Nav href="/dashboard?type=diagnosis" icon={LucideListChecks} label="Diagnóstico"/>
          <Nav href="/dashboard?type=remediation" icon={LucideCircleCheckBig} label="Remediación"/>
          
        </div>
      </div>
      <Image
        src="/images/procilogo.svg"
        alt='none'
        width={100}
        height={150}
        className='mt-auto pt-4 mb-5 select-none self-end transition-all duration-200 dark:invert-0 invert-100'
      />
    </div>
  )
}


function Nav({ icon, label, href }: { icon: LucideIcon, label: string, href: string }) {
  const Icon = icon
  return (
    <Link href={href} className="w-fit">
      <div className="flex flex-col gap-1 break-words hover:scale-105 duration-150 ease-linear items-center justify-center p-2 border-cyan-700 dark:border-accent-foreground
          border-2 rounded-2xl max-w-24 text-center h-32 min-w-48 text-cyan-800 dark:text-accent-foreground">
        <Icon size={60} className="mt-auto"/>
        <h1 className="text-xl font-semibold">{label}</h1>
      </div>
    </Link>
  )
}