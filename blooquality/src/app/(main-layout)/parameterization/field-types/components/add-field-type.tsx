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
import { createFieldTypeSchema, type FieldType, type CreateFieldTypeRequest } from '@/lib/schema/parametization/field-type';
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
import { createFieldType, editFieldType } from '../actions/field-type-actions';
import { unwrapApiResponsePromise } from '@/lib/api';
import type { ApiException } from '@/lib/schema/api-types';

/**
 * Reuse the component to make the edit requests
 */
export function AddFieldType({
  className,
  data, 
  onDataSuccess
}: React.ComponentProps<'div'> & AddDataProps<FieldType>) {
  const queryClient = useQueryClient();
  const createFieldTypeQuery = useMutation<FieldType, ApiException, CreateFieldTypeRequest>({
    mutationKey: ['create', 'field-type'],
    mutationFn: async (formData: CreateFieldTypeRequest) =>{
      if(data){
        return unwrapApiResponsePromise(editFieldType(data.id, formData))
      }else{
        return unwrapApiResponsePromise(createFieldType(formData))
      }
    },
    onSuccess: (d) => {
      queryClient.invalidateQueries({ queryKey: ['field-type'] });
      if(data){
        toast.warning(`Se ha editado correctamente`);
      }else{
        toast.success(`Se ha creado correctamente`);
      }
      onDataSuccess(d)
    },
    onError: async (_e) => {
      toast.error(`Ha ocurrido un error al crear los datos`);
    },
  });

  const form = useForm<CreateFieldTypeRequest>({
    resolver: zodResolver(createFieldTypeSchema),
    values: data,
    //If no default values are set, React is going to throw an error because data could undefined
    defaultValues: {
      name: ''
    }
  });
  const onSubmit = (data: CreateFieldTypeRequest) => {
    createFieldTypeQuery.mutate(data);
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
          <Button type="submit" disabled={createFieldTypeQuery.isPending}>
            Crear
          </Button>
        </form>
      </Form>
    </div>
  );
}
