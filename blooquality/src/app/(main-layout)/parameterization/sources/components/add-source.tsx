'use client';
import {
  createSourceSchema,
  type SourceRelations,
  type CreateSourceRequest,
} from '@/lib/schema/parametization/source';
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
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
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuRadioItem,
} from '@/components/ui/dropdown-menu';
import { useQueryClient, useMutation, useQuery } from '@tanstack/react-query';
import {
  type ControllerRenderProps,
  type FieldValues,
  useForm,
} from 'react-hook-form';
import { toast } from 'sonner';
import { useEffect } from 'react';
import { Mirage } from '@/components/ui/mirage';
import { DropdownMenuRadioGroup } from '@radix-ui/react-dropdown-menu';
import type { Subsidiary } from '@/lib/schema/parametization/subsidiary';
import { ComboboxSearchOne } from '@/components/ui/combobox-search';
import { createSource, editSource } from '../actions/source-actions';
import { getSubsidiaries } from '../../subsidiaries/actions/subsidiary-actions';
import { getAvailableTables } from '@/actions/table-actions';
import type { ApiException } from '@/lib/schema/api-types';
import type { ApiResponse } from '@/lib/handler/api-exception-handler';
import { unwrapApiResponsePromise } from '@/lib/api';

export function AddSource({
  className,
  onDataSuccess,
  data,
}: React.ComponentProps<'div'> & AddDataProps<SourceRelations>) {
  const queryClient = useQueryClient();
  const createMessageQuery = useMutation<
    SourceRelations,
    ApiException,
    CreateSourceRequest
  >({
    mutationKey: ['create', 'source'],
    mutationFn: async (formData: CreateSourceRequest) => {
      let res: ApiResponse<SourceRelations>
      if (data) {
        res = await editSource(data.id, formData)
      } else {
        res = await createSource(formData)
      }
      if (!res.ok){
        throw res.error
      }
      return res.data
    },
    onSuccess: (res: SourceRelations) => {
      toast.success(`Se ha creado correctamente`);
      queryClient.invalidateQueries({ queryKey: ['sources'], exact: false });
      onDataSuccess(res);
    },
    onError: async (e) => {
      switch (e.code) {
        case "SOURCE_NAME_EXISTS": {
          toast.warning(
            `Ya existe una fuente con ese nombre`,
          );
          break
        }
        case "SOURCE_SOURCE_TABLE_EXISTS": {
          toast.warning(
            `Ya existe una fuente que referencia a esa tabla`,
          );
          break
        }
        default: {
          toast.error(
            `Ha ocurrido un error, inténtalo luego`,
          );
          break
        }
      }
    },
  });

  let values: CreateSourceRequest | undefined;
  if (data) {
    const { subsidiary, ...rest } = data;
    values = { ...rest, subsidiaryId: subsidiary?.id };
  }
  const form = useForm<CreateSourceRequest>({
    resolver: zodResolver(createSourceSchema),
    values,
    defaultValues: {
      name: '',
      sourceTable: '',
      subsidiaryId: '' as any,
    },
  });

  const onSubmit = (data: CreateSourceRequest) => {
    createMessageQuery.mutate(data);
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

          {data ? (
            <p>Tabla: {data.sourceTable}</p>
          ) : (
            <FormField
              control={form.control}
              name="sourceTable"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Tabla de origen</FormLabel>
                  <FormControl>
                    <AvailableTables field={field} disabled={data !== undefined}/>
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          )}

          <FormField
            control={form.control}
            name="subsidiaryId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Filial</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<Subsidiary>
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getSubsidiaries(s))}
                    onDataChange={(n) => {
                      field.onChange(n?.id);
                    }}
                    queryParamName={'name'}
                    initialValue={data?.subsidiary}
                    disabled={data !== undefined}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <Button type="submit" disabled={createMessageQuery.isPending}>
            {data ? 'Editar' : 'Crear'}
          </Button>
        </form>
      </Form>
    </div>
  );
}

function AvailableTables<T extends FieldValues>({
  field, disabled=false
}: { field: ControllerRenderProps<T>; disabled?: boolean }) {
  const availableDatabasesQuery = useQuery<string[]>({
    queryKey: ['tables'],
    queryFn: async () => getAvailableTables(),
  });

  useEffect(() => {
    if (availableDatabasesQuery.isError) {
      toast.error(`Error al obtener tablas disponibles`);
    }
  }, [availableDatabasesQuery.isError]);

  if (availableDatabasesQuery.isError) {
    return <p>Ocurrió un error al obtener las bases de datos</p>;
  }
  if (availableDatabasesQuery.isFetching) {
    return (
      <div className="flex flex-col items-center ">
        <Mirage size={50} speed={2.5} />
      </div>
    );
  }

  if (availableDatabasesQuery.data) {
    if (availableDatabasesQuery.data.length === 0) {
      return <p>No hay tablas disponibles</p>;
    }
  }
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild disabled={disabled}>
        <Button variant={'outline'} className="w-full text-start">
          <span className="text-left w-full">
            {!field.value ? 'Escoge' : field.value}
          </span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        <DropdownMenuLabel>Tablas de Postgres disponibles</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuRadioGroup
          value={field.value}
          onValueChange={field.onChange}
        >
          {availableDatabasesQuery.data?.map((table, idx) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: Dont have anything more to attach the key
            <DropdownMenuRadioItem key={idx} value={table}>
              {table}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}