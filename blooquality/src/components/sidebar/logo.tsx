'use client'
import { useTheme } from 'next-themes'
import Image from 'next/image'
import { useEffect, useState } from 'react'

export function Logo({width = 100, height = 250, className}: {width?: number, height?:number} & React.ComponentPropsWithoutRef<'img'>) {
  const { theme } = useTheme()
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

  if (!mounted) return null

  return (
    <Image src={`/images/logo${theme === 'dark' ? '_dark': ''}.png`} alt="Logo" width={width} height={height} className={className}/>
  )
}