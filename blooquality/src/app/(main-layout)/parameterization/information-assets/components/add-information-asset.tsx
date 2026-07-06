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
import type { AddDataProps } from '@/components/shared/crud-table/crud-table';
import {
  createInformationAssetSchema,
  type InformationAssetRelations,
  type CreateInformationAsset,
} from '@/lib/schema/parametization/information-asset';
import {
  ClassificationLabels,
  ConfidentialityLabels,
  FormatLabels,
  IntegrityLabels,
  LanguageLabels,
  UpdateFrequencyLabels,
} from '@/constants/enums';
import {
  ComboboxSearch,
  ComboboxSearchOne,
} from '@/components/ui/combobox-search';
import type {
  Subsidiary,
} from '@/lib/schema/parametization/subsidiary';
import type {
  Source,
} from '@/lib/schema/parametization/source';
import { Dropdown } from '@/components/shared/internal-forms/dropdown';
import { createInformationAsset, editInformationAsset } from '../actions/information-assets-actions';
import { getSources } from '../../sources/actions/source-actions';
import { getSubsidiaries } from '../../subsidiaries/actions/subsidiary-actions';
import { unwrapApiResponsePromise } from '@/lib/api';
import type { ApiException } from '@/lib/schema/api-types';

/**
 * Reuse the component to make the edit requests
 */
export function AddInformationAsset({
  className,
  data,
  onDataSuccess,
}: React.ComponentProps<'div'> & AddDataProps<InformationAssetRelations>) {
  const queryClient = useQueryClient();
  const createFieldTypeQuery = useMutation<
    InformationAssetRelations,
    ApiException,
    CreateInformationAsset
  >({
    mutationKey: ['create', 'information-asset'],
    mutationFn: async (formData: CreateInformationAsset) => {
      if (data) {
        return unwrapApiResponsePromise(editInformationAsset(data.id, formData))
      } else {
        return unwrapApiResponsePromise(createInformationAsset(formData))
      }
    },
    onSuccess: (d) => {
      if (data) {
        toast.warning(`Se ha editado correctamente`);
      } else {
        toast.success(`Se ha creado correctamente`);
      }
      queryClient.invalidateQueries({
        queryKey: ['information-assets'],
        exact: false,
      });
      onDataSuccess(d);
    },
    onError: (e) => {
      switch(e.code){
        case "INFORMATION_ASSET_NAME_EXISTS":{
          toast.warning("Ya existe un activo de información con ese nombre")
          break
        }
        default: {
          toast.error("Ha ocurrido un error, inténtalo más tarde")
          break
        }
      }
    },
  });

  let values: CreateInformationAsset | undefined
  if(data){
    const {subsidiary, sources, ...rest} = data
    values = {
      ...rest,
      sourceIds: sources.map(s => s.id) as [number, ...number[]], // api is never going to return an empty array
      subsidiaryId: subsidiary.id
    }
  }
  const form = useForm<CreateInformationAsset>({
    resolver: zodResolver(createInformationAssetSchema),
    values,
    defaultValues: {
      name: '',
      classificationType: '' as any,
      confidentiality: '' as any,
      custodian: '',
      integrity: '' as any,
      dependency: '',
      format: '' as any,
      language: '' as any,
      updateFrequency: '' as any,
      subsidiaryId: 0,
      sourceIds: [],
    },
  });

  const onSubmit = (data: CreateInformationAsset) => {
    createFieldTypeQuery.mutate(data);
  };
  return (
    <div className={className}>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="grid grid-cols-1  gap-y-3 gap-x-5"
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
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="sourceIds"
            render={({ field }) => (
              <FormItem className="md:col-span-2">
                <FormLabel>Fuente</FormLabel>
                <FormControl>
                  <ComboboxSearch<Source>
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getSources(s))}
                    onDataChange={(n) => {
                      field.onChange(n.map(s => s.id));
                    }}
                    queryParamName={'name'}
                    values={data?.sources}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="classificationType"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Tipo de clasificación</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Clasificación"
                    labels={ClassificationLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="confidentiality"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Confidencialidad</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Confidencialidad"
                    labels={ConfidentialityLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="custodian"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Encargado</FormLabel>
                <FormControl>
                  <Input placeholder="Encargado" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="integrity"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Integridad</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Integridad"
                    labels={IntegrityLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="dependency"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Área</FormLabel>
                <FormControl>
                  <Input placeholder="Área" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="format"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Formato</FormLabel>
                <FormControl>
                  <Dropdown field={field} label="SQL" labels={FormatLabels} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="language"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Lenguaje</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Lenguaje"
                    labels={LanguageLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="updateFrequency"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Frecuencia de actualización</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Actualización"
                    labels={UpdateFrequencyLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <Button
            type="submit"
            disabled={createFieldTypeQuery.isPending}
            className="md:col-span-2"
          >
            {data ? 'Editar' : 'Crear'}
          </Button>
        </form>
      </Form>
    </div>
  );
}