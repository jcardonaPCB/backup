import { Button } from '@/components/ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import type { ControllerRenderProps, FieldValues } from 'react-hook-form';

export function Dropdown<T extends FieldValues, TEnum extends string>({
  field,
  label,
  labels,
  disabled = false
}: {
  field: ControllerRenderProps<T>;
  label: string;
  labels: Record<TEnum, string>;
  disabled?: boolean
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild disabled={disabled}>
        <Button variant={'outline'} className="w-full text-start">
          <span className="text-left w-full">
            {!field.value ? 'Escoge' : labels[field.value]}
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        <DropdownMenuLabel>{label}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuRadioGroup
          value={field.value}
          onValueChange={field.onChange}
        >
          {Object.entries(labels).map(([k, label]) => (
            <DropdownMenuRadioItem key={k} value={k}>
              {label as string}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
