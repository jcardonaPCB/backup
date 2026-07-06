'use client'
import {motion} from 'framer-motion'
export function Anim() {
  return (
    // biome-ignore lint/performance/noImgElement: use image from framer-motion
    <motion.img
      src="/images/landing/c1.png"
      width={700}
      height={150}
      className='absolute top-0 right-0 translate-x-2/5 -translate-y-32'
      animate={{rotate: 360}}
      transition={{rotate: {duration: 60, ease: 'linear', repeat: Number.POSITIVE_INFINITY}}}
    />
  )
}