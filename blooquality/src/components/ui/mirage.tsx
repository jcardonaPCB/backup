import { Mirage as InternalMirage} from 'ldrs/react'
import 'ldrs/react/Mirage.css'
import { useTheme } from 'next-themes'

// Default values shown
export function Mirage({size = 2.5, speed = 3.5}: {size?: number, speed?: number}){
  const {theme} = useTheme()
  return <InternalMirage size={size} speed={speed} color={theme === 'light' ? 'black': 'white'}/>
}