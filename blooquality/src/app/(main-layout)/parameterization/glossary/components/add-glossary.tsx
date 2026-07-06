'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Input } from '@/components/ui/input';
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form';
import { Button } from '@/components/ui/button';
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
import type { ApiException } from '@/lib/schema/api-types';
import {
  createGlossarySchema,
  type CreateGlossaryRequest,
  type GlossaryRelations,
} from '@/lib/schema/data/glossary';
import { Textarea } from '@/components/ui/textarea';
import { ComboboxSearch } from '@/components/ui/combobox-search';
import type {
  SourceFieldRelations,
} from '@/lib/schema/parametization/source-field';
import { getSourceFields } from '../../source-fields/actions/source-fields-actions';
import { createGlossary, editGlossary } from '../actions/glossary-actions';
import { unwrapApiResponsePromise } from '@/lib/api';

export function AddGlossary({
  data,
  className,
  onDataSuccess,
}: React.ComponentProps<'div'> & AddDataProps<GlossaryRelations>) {
  const queryClient = useQueryClient();
  const createGlossaryQuery = useMutation<
    GlossaryRelations,
    ApiException,
    CreateGlossaryRequest
  >({
    mutationKey: ['create', 'glossary'],
    mutationFn: async (formData: CreateGlossaryRequest) => {
      if (data) {
        return unwrapApiResponsePromise(editGlossary(data.id, formData))
      } else {
        return unwrapApiResponsePromise(createGlossary(formData))
      }
    },
    onSuccess: (d) => {
      queryClient.invalidateQueries({
        queryKey: ['glossary'],
        exact: false,
      });
      if (data) {
        toast.warning(`Se ha editado correctamente`);
      } else {
        toast.success(`Se ha creado correctamente`);
      }
      onDataSuccess(d);
    },
    onError: async (e) => {
      switch (e.code) {
        case "GLOSSARY_NAME_EXISTS": {
          toast.warning(
            `Ya existe una entrada en el glosario con este nombre`,
          );
          break
        }
        default: {
          toast.error(
            `Ocurrió un error, intentalo luego`,
          );
          break
        }
      }
    },
  });

  let values: CreateGlossaryRequest | undefined;
  if (data) {
    values = {
      ...data,
      sourceFieldIds: data.sourceFields.map((s) => s.id),
    };
  }
  const form = useForm<CreateGlossaryRequest>({
    resolver: zodResolver(createGlossarySchema),
    values,
    //If no default values are set, React is going to throw an error because data could undefined
    defaultValues: {
      name: '',
      description: '',
      sourceFieldIds: [],
    },
  });
  const onSubmit = (data: CreateGlossaryRequest) => {
    createGlossaryQuery.mutate(data);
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
                  <Input placeholder="Nombre del campo" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="description"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Significado</FormLabel>
                <FormControl>
                  <Textarea placeholder="Significado" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="sourceFieldIds"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Campos fuente</FormLabel>
                <FormControl>
                  <ComboboxSearch<SourceFieldRelations>
                    // * In reality all queries are going to bring the entities with its relations,
                    // * generally i dont state it because is not necessary.
                    // * in this case it is because dataLabelFn is directly stated
                    // * ts complains but is not that important
                    values={data?.sourceFields as unknown as SourceFieldRelations[]}
                    dataLabel="name" // ignored delete when deprecated
                    dataLabelFn={(s) => `${s.source.name} - ${s.name}`}
                    fetchFn={s => unwrapApiResponsePromise(getSourceFields(s))}
                    onDataChange={(s) => field.onChange(s.map((s) => s.id))}
                    queryParamName="name"
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <Button type="submit" disabled={createGlossaryQuery.isPending}>
            {data ? 'Editar' : 'Crear'}
          </Button>
        </form>
      </Form>
    </div>
  );
}
