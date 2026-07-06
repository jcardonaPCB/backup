'use client';

import { cn } from '@/lib/utils';
import { format } from 'date-fns';
import { Button } from '../../ui/button';
import { FormControl } from '../../ui/form';
import { Popover, PopoverContent, PopoverTrigger } from '../../ui/popover';
import type { ControllerRenderProps, FieldValues } from 'react-hook-form';
import { Calendar } from '@/components/ui/calendar';
import { LucideCalendar } from 'lucide-react';

export function DatePicker<T extends FieldValues>({
  field,
}: { field: ControllerRenderProps<T> }) {
  return (
    <Popover>
      <PopoverTrigger asChild>
        <FormControl>
          <Button
            variant={'outline'}
            className={cn(
              'w-[240px] pl-3 text-left font-normal',
              !field.value && 'text-muted-foreground',
            )}
          >
            {field.value ? (
              format(field.value, 'PPP')
            ) : (
              <span>Selecciona fecha</span>
            )}
            <LucideCalendar className="ml-auto h-4 w-4 opacity-50" />
          </Button>
        </FormControl>
      </PopoverTrigger>
      <PopoverContent className="w-auto p-0" align="start">
        <Calendar
          mode="single"
          selected={field.value}
          onSelect={field.onChange}
          disabled={(date) =>
            date > new Date() || date < new Date('1900-01-01')
          }
        />
      </PopoverContent>
    </Popover>
  );
}
