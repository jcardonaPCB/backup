'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import {
  useForm,
} from 'react-hook-form';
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
import {
  editSourceFieldSchema,
  type SourceFieldRelations,
  type EditSourceFieldRequest,
} from '@/lib/schema/parametization/source-field';
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
import { ComboboxSearchOne } from '@/components/ui/combobox-search';
import type { FieldType } from '@/lib/schema/parametization/field-type';
import { editSourceField } from '../actions/source-fields-actions';
import { getFieldType } from '../../field-types/actions/field-type-actions';
import { unwrapApiResponsePromise } from '@/lib/api';
import type { ApiException } from '@/lib/schema/api-types';

export function EditSourceField({
  className,
  onDataSuccess,
  data,
}: React.ComponentProps<'div'> & AddDataProps<SourceFieldRelations>) {
  //This component is not used for add, but the on "addProps" data is optional, to avoid more types check the type but is guarantee that is not
  //going to be undefined

  const queryClient = useQueryClient();
  const createMessageQuery = useMutation<
    SourceFieldRelations,
    ApiException,
    EditSourceFieldRequest
  >({
    mutationKey: ['create', 'source-fields'],
    mutationFn: async (formData: EditSourceFieldRequest) => {
      return unwrapApiResponsePromise(editSourceField(data?.id || 0, formData)) // should not happen tho
    },
    onSuccess: (res) => {
      toast.success(`Se ha editado correctamente`);
      onDataSuccess(res);
      queryClient.invalidateQueries({
        queryKey: ['source-fields'],
        exact: false,
      });
    },
    onError: async (_e) => {
      toast.error(`Ha ocurrido un error al editar el campo fuente`);
    },
  });

  const form = useForm<EditSourceFieldRequest>({
    resolver: zodResolver(editSourceFieldSchema),
    values: {
      typeId: data?.type?.id ?? 0,
      friendlyName: data?.friendlyName ?? '',
    },
  });
  const onSubmit = (data: EditSourceFieldRequest) => {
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
            name="friendlyName"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Nombre amigable</FormLabel>
                <FormControl>
                  <Input placeholder="Nombre amigable" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />


          <FormField
            control={form.control}
            name="typeId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Tipo de campo</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<FieldType>
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getFieldType(s))}
                    onDataChange={(n) => {
                      field.onChange(n?.id);
                    }}
                    queryParamName={'name'}
                    initialValue={data?.type ?? undefined}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <Button type="submit" disabled={createMessageQuery.isPending}>
            Editar
          </Button>
        </form>
      </Form>
    </div>
  );
}