import { Helix as InternalHelix } from 'ldrs/react';
import 'ldrs/react/Helix.css';
import { useTheme } from 'next-themes';
import { useEffect, useState } from 'react';

export function Helix({ size, speed }: { size: number; speed: number }) {
  const { theme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) return null;
  if (theme === 'light') return <InternalHelix size={size} speed={speed} color="black" />;
  else return <InternalHelix size={size} speed={speed} color="white" />;
}
