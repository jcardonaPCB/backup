import {
  type CompanyFilters,
  getSubsidiarySchema,
} from '@/lib/schema/parametization/subsidiary';
import type { FilterComponentProps } from '@/components/shared/crud-table/crud-table';
import { Button } from '@/components/ui/button';
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form';
import { Input } from '@/components/ui/input';
import { zodResolver } from '@hookform/resolvers/zod';
import { LucideFilterX, LucideListFilterPlus } from 'lucide-react';
import { useForm } from 'react-hook-form';

export function FiltersCompany({
  className,
  columnFilters,
  setColumnFilters,
}: React.ComponentProps<'div'> & FilterComponentProps<CompanyFilters>) {
  const form = useForm<CompanyFilters>({
    resolver: zodResolver(getSubsidiarySchema),
    values: columnFilters,
    defaultValues: {
      contact: '',
      name: '',
      nit: '',
      id: '' as any,
    },
  });
  const onSubmit = (data: CompanyFilters) => {
    setColumnFilters(
      Object.fromEntries(
        Object.entries(data).filter(([_, v]) => v !== undefined && v !== ''),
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
            name="nit"
            render={({ field }) => (
              <FormItem>
                <FormLabel>NIT</FormLabel>
                <FormControl>
                  <Input placeholder="XXXXXX" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="contact"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Contacto</FormLabel>
                <FormControl>
                  <Input placeholder="3..." {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <div className="flex gap-1">
            <Button
              title="Limpiar filtros"
              type='button'
              onClick={() => setColumnFilters({})}
              className='ml-auto'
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
