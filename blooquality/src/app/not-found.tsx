import { LucideSearchX } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

export default async function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center w-screen h-screen gap-2">
      <LucideSearchX size={80}/>
      <h1 className="text-4xl font-extrabold">404</h1>
      <h2 className="text-2xl">No encontrado</h2>
      <Link href='/'>
        <Button>
          Inicio
        </Button>
      </Link>
    </div>
  )
}