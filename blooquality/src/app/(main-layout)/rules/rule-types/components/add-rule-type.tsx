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
import { createRuleTypeSchema, type CreateRuleTypeRequest, type RuleType } from '@/lib/schema/rules/rule-type';
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
import { createRuleType, editRuleType } from '../actions/rule-type-actions';
import type { ApiException } from '@/lib/schema/api-types';
import { unwrapApiResponsePromise } from '@/lib/api';

export function AddRuleType({
  data,
  className, 
  onDataSuccess
}: React.ComponentProps<'div'> & AddDataProps<RuleType>) {
  const queryClient = useQueryClient();
  const createFieldTypeQuery = useMutation<RuleType, ApiException, CreateRuleTypeRequest>({
    mutationKey: ['create', 'rule-type'],
    mutationFn: async (formData: CreateRuleTypeRequest) =>{
      if(data){
        return unwrapApiResponsePromise(editRuleType(data.id, formData))
      }else{
        return unwrapApiResponsePromise(createRuleType(formData))
      }
    },
    onSuccess: (d) => {
      queryClient.invalidateQueries({ queryKey: ['rule-type'], exact: false});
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

  const form = useForm<CreateRuleTypeRequest>({
    resolver: zodResolver(createRuleTypeSchema),
    values: data,
    //If no default values are set, React is going to throw an error because data could undefined
    defaultValues: {
      name: ''
    }
  });
  const onSubmit = (data: CreateRuleTypeRequest) => {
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
