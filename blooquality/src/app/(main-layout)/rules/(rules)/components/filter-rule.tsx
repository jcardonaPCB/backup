import { _getRuleSchema, type RuleFilters } from '@/lib/schema/rules/rule';
import type { FilterComponentProps } from '@/components/shared/crud-table/crud-table';
import { Button } from '@/components/ui/button';
import { DropdownMenu, DropdownMenuContent, DropdownMenuLabel, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form';
import { Input } from '@/components/ui/input';
import { RuleStatusLabels, RuleTypeLabels } from '@/constants/enums';
import { zodResolver } from '@hookform/resolvers/zod';
import { LucideFilterX, LucideListFilterPlus } from 'lucide-react';
import { type ControllerRenderProps, type FieldValues, useForm } from 'react-hook-form';

export function FiltersRule({
  className,
  columnFilters,
  setColumnFilters,
}: React.ComponentProps<'div'> &
  FilterComponentProps<RuleFilters>) {
  const form = useForm<RuleFilters>({
    resolver: zodResolver(_getRuleSchema),
    values: columnFilters,
    defaultValues: {
      name: '',
      id: '' as any,
    },
  });
  const onSubmit = (data: RuleFilters) => {
    setColumnFilters(
      Object.fromEntries(
        Object.entries(data).filter(([_, v]) => v != null && v !== ''),
      ),
    );
  };
  return (
    <div className={className}>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="flex flex-col gap-3"
        >
          <FormField
            control={form.control}
            name="id"
            render={({ field }) => (
              <FormItem>
                <FormLabel>ID</FormLabel>
                <FormControl>
                  <Input placeholder="ID" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="name"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Nombre</FormLabel>
                <FormControl>
                  <Input placeholder="Nombre" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          
          <FormField
            control={form.control}
            name="type"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Tipo</FormLabel>
                <FormControl>
                  <Dropdown field={field} label='Tipo' labels={RuleTypeLabels}/>
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="status"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Estado</FormLabel>
                <FormControl>
                  <Dropdown field={field} label='Estado' labels={RuleStatusLabels}/>
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <div className="flex gap-1">
            <Button
              title="Limpiar filtros"
              type="button"
              onClick={() => setColumnFilters({})}
              className="ml-auto"
              variant={'destructive'}
            >
              Limpiar <LucideFilterX />
            </Button>
            <Button type="submit" variant={'outline'}>
              Filtrar <LucideListFilterPlus />
            </Button>
          </div>
        </form>
      </Form>
    </div>
  );
}

function Dropdown<T extends FieldValues, TEnum extends string>({
  field,
  label,
  labels,
}: {
  field: ControllerRenderProps<T>;
  label: string;
  labels: Record<TEnum, string>;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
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