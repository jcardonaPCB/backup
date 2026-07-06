'use client'
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { LucideMoon, LucideSun } from "lucide-react";
import { useTheme } from "next-themes";
import Image from 'next/image'
import { useEffect, useState } from "react";

export function SignInHeader({className}: React.ComponentProps<'div'>){
  const {theme, setTheme} = useTheme()
  const toggleTheme = ()=>{
    if(theme === 'dark'){
      setTheme('light')
    }else{
      setTheme('dark')
    }
  }

  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) return null;
  return (
    <div className={cn("flex w-full px-12 py-2 justify-between",className)}>
      <Image src='/images/procilogo.svg' alt="ProciLogo" width='100' height='100' className="invert dark:invert-0 transition duration-300"/>
      <Button size={'icon'} variant={'outline'} title="Cambiar tema" onClick={toggleTheme} className="cursor-pointer">
        {theme === 'dark' ? <LucideSun/>:<LucideMoon/>}
      </Button>
    </div>
  )
}