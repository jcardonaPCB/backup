'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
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
  createCronJobSchema,
  type CronJobRelations,
  type CreateCronJobRequest,
} from '@/lib/schema/config/cron-job';
import { Dropdown } from '@/components/shared/internal-forms/dropdown';
import { CronJobFrequencyLabels, CronJobTypeLabels } from '@/constants/enums';
import { ComboboxSearchOne } from '@/components/ui/combobox-search';
import type { InformationAsset } from '@/lib/schema/parametization/information-asset';
import { createCronJob, editCronJob } from '../actions/cron-job-actions';
import { getInformationAssets } from '@/app/(main-layout)/parameterization/information-assets/actions/information-assets-actions';
import { unwrapApiResponsePromise } from '@/lib/api';

export function AddCronJob({
  data,
  className,
  onDataSuccess,
}: React.ComponentProps<'div'> & AddDataProps<CronJobRelations>) {
  const queryClient = useQueryClient();
  const createFieldTypeQuery = useMutation<
    CronJobRelations,
    ApiException,
    CreateCronJobRequest
  >({
    mutationKey: ['create', 'rule-type'],
    mutationFn: async (formData: CreateCronJobRequest) => {
      if (data) {
        return unwrapApiResponsePromise(editCronJob(data.id, formData))
      } else {
        return unwrapApiResponsePromise(createCronJob(formData))
      }
    },
    onSuccess: (d) => {
      queryClient.invalidateQueries({ queryKey: ['cron-jobs'], exact: false });
      if (data) {
        toast.warning(`Se ha editado correctamente`);
      } else {
        toast.success(`Se ha creado correctamente`);
      }
      onDataSuccess(d);
    },
    onError: async (_e) => {
      toast.error(
        `Ha ocurrido un error, inténtalo luego`,
      );
    },
  });

  let values: CreateCronJobRequest | undefined;
  if (data) {
    values = {
      ...data,
      informationAssetId: data.informationAsset.id,
    };
  }
  const form = useForm<CreateCronJobRequest>({
    resolver: zodResolver(createCronJobSchema),
    values,
    //If no default values are set, React is going to throw an error because data could undefined
    defaultValues: {
      frequency: '' as any,
      informationAssetId: '' as any,
      type: '' as any,
    },
  });
  const onSubmit = (data: CreateCronJobRequest) => {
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
            name="type"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Tipo</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Tipo"
                    labels={CronJobTypeLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="frequency"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Frecuencia de ejecución</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Frecuencia"
                    labels={CronJobFrequencyLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="informationAssetId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Activo de información</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<InformationAsset>
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getInformationAssets(s))}
                    onDataChange={(s) => field.onChange(s?.id)}
                    queryParamName="name"
                    initialValue={data?.informationAsset}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <Button type="submit" disabled={createFieldTypeQuery.isPending}>
            {data ? 'Editar': 'Crear'}
          </Button>
        </form>
      </Form>
    </div>
  );
}
