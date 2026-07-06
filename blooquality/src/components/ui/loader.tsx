'use client'
import { cn } from '@/lib/utils'
import {motion} from 'framer-motion'
export function Loader({className}: React.ComponentPropsWithoutRef<'div'>){
  return (
    <div className={cn("flex items-center justify-center h-full w-full", className)}>
      <motion.img
        src={'/images/icon.png'}
        height={50}
        width={50}
        initial={{opacity:0}}
        animate={{rotate: 360, opacity: 1}}
        exit={{opacity:0}}
        transition={{rotate: {duration: 5, ease: 'linear', repeat: Number.POSITIVE_INFINITY}, opacity:{duration:0.2, ease:'easeIn'}}}
      />
    </div>
  )
}