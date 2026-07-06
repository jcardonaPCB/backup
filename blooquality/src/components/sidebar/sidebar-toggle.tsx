import type { ComponentProps } from 'react';

import { type SidebarTrigger, useSidebar } from '@/components/ui/sidebar';
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip';

import { Button } from '../ui/button';
import { SidebarCloseIcon } from 'lucide-react';

export function SidebarToggle({
  className,
}: ComponentProps<typeof SidebarTrigger>) {
  const { toggleSidebar, open } = useSidebar();

  return (
    <Tooltip>
      <TooltipTrigger asChild className={className}>
        <Button
          onClick={toggleSidebar}
          variant="outline"
          className={`rounded-full p-2 shadow-lg`}
          size="icon"
        >
          <SidebarCloseIcon />
        </Button>
      </TooltipTrigger>
      <TooltipContent align="start">{open ? 'Cerrar barra lateral': 'Abrir barra lateral'}</TooltipContent>
    </Tooltip>
  );
}
