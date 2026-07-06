'use client';

import { LucideBadgeX } from 'lucide-react';
import { Button } from '@/components/ui/button';

export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex flex-col w-full h-full items-center justify-center gap-3">
      <LucideBadgeX size={80} />
      <h1>Ha ocurrido un error al obtener los datos {error.digest ? `, digest: ${error.digest}`: ``}</h1>
      <Button onClick={reset}>Reintentar</Button>
    </div>
  );
}
