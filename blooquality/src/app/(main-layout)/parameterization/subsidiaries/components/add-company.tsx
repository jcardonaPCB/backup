'use client';

import {
  type CreateSubsidiaryRequest,
  type SubsidiaryRelations,
  createSubsidiarySchema,
} from '@/lib/schema/parametization/subsidiary';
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
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
import { ComboboxSearch } from '@/components/ui/combobox-search';
import type { BlooUser } from '@/lib/schema/extra/user';
import { createSubsidiary, editSubsidiary } from '../actions/subsidiary-actions';
import { getUsers } from '@/actions/iam-user-actions';
import type { ApiException } from '@/lib/schema/api-types';
import { unwrapApiResponsePromise } from '@/lib/api';

export function AddCompany({
  className,
  onDataSuccess,
  data,
}: React.ComponentProps<'div'> & AddDataProps<SubsidiaryRelations>) {
  const queryClient = useQueryClient();
  const createMessageQuery = useMutation<
    SubsidiaryRelations,
    ApiException,
    CreateSubsidiaryRequest
  >({
    mutationKey: ['create', 'companies'],
    mutationFn: async (formData: CreateSubsidiaryRequest) => {
      if (data) {
        return unwrapApiResponsePromise(editSubsidiary(data.id, formData)) 
      } else {
        return unwrapApiResponsePromise(createSubsidiary(formData))
      }
    },
    onSuccess: (res: SubsidiaryRelations) => {
      toast.success(`Se ha creado correctamente`);
      onDataSuccess(res);
      queryClient.invalidateQueries({ queryKey: ['companies'], exact: false });
    },
    onError: async (e) => {
      switch (e.code) {
        case "SUBSIDIARY_NAME_EXISTS": {
          toast.warning(
            `Ya existe una filial con ese nombre`,
          );
          break
        }
        case "SUBSIDIARY_NIT_EXISTS": {
          toast.warning(
            `Ya existe una filial con ese NIT`,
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
  let values: any
  if (data) {
    const { users, ...rest } = data
    values = { ...rest, users: users.map(u => ({ id: u.id, username: u.username })) }
  }
  const form = useForm<CreateSubsidiaryRequest>({
    resolver: zodResolver(createSubsidiarySchema),
    values: values,
    defaultValues: {
      contact: '',
      name: '',
      nit: '',
      users: values?.users
    },
  });
  const onSubmit = (data: CreateSubsidiaryRequest) => {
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

          <FormField
            control={form.control}
            name="users"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Usuarios miembros</FormLabel>
                <FormControl>
                  <ComboboxSearch<BlooUser>
                    dataLabel="username"
                    //@ts-ignore
                    fetchFn={s => getUsers(s.get("username"))}
                    onDataChange={(n) => { field.onChange(n) }}
                    queryParamName={'username'}
                    values={values?.users}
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