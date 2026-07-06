'use client'
import { Helix } from "@/components/ui/helix";

export default function Loading(){
  return (
    <div className="flex w-full h-full items-center justify-center">
      <Helix size={50} speed={2.5}/>
    </div>
  )
}