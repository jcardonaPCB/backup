'use client';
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
import { zodResolver } from '@hookform/resolvers/zod';
import { useQueryClient, useMutation } from '@tanstack/react-query';
import {
  useForm,
  useWatch,
} from 'react-hook-form';
import { toast } from 'sonner';
import { ComboboxSearchOne } from '@/components/ui/combobox-search';
import {
  createFindingSchema,
  type CreateFindingRequest,
  type FindingRelations,
} from '@/lib/schema/diagnosis/finding';
import { Textarea } from '@/components/ui/textarea';
import type { InformationAsset } from '@/lib/schema/parametization/information-asset';
import type { SourceFieldRelations } from '@/lib/schema/parametization/source-field';
import type { Rule } from '@/lib/schema/rules/rule';
import { DatePicker } from '@/components/shared/internal-forms/date-picker';
import { Dropdown } from '@/components/shared/internal-forms/dropdown';
import { Input } from '@/components/ui/input';
import { getSourceFields } from '@/app/(main-layout)/parameterization/source-fields/actions/source-fields-actions';
import { getInformationAssets } from '@/app/(main-layout)/parameterization/information-assets/actions/information-assets-actions';
import { getRules } from '@/app/(main-layout)/rules/(rules)/actions/rule-actions';
import { createFinding, editFinding } from '../actions/findings-actions';
import { unwrapApiResponsePromise } from '@/lib/api';
import type { ApiException } from '@/lib/schema/api-types';

export function AddFinding({
  className,
  onDataSuccess,
  data,
}: React.ComponentProps<'div'> & AddDataProps<FindingRelations>) {
  const queryClient = useQueryClient();
  const createMessageQuery = useMutation<
    FindingRelations,
    ApiException,
    CreateFindingRequest
  >({
    mutationKey: ['create', 'finding'],
    mutationFn: async (formData: CreateFindingRequest) => {
      if (data) {
        return unwrapApiResponsePromise(editFinding(data.id, formData))
      } else {
        return unwrapApiResponsePromise(createFinding(formData))
      }
    },
    onSuccess: (res: FindingRelations) => {
      toast.success(`Se ha creado correctamente`);
      queryClient.invalidateQueries({ queryKey: ['findings'], exact: false });
      onDataSuccess(res);
    },
    onError: async (_e) => {
      toast.error(
        `Ha ocurrido un error al crear el hallazgo`,
      );
    },
  });

  let values: CreateFindingRequest | undefined;
  if (data) {
    values = {
      ...data,
      informationAssetId: data.informationAsset.id,
      sourceFieldId: data.sourceField.id,
      ruleId: data.rule.id,
    };
  }
  const form = useForm<CreateFindingRequest>({
    resolver: zodResolver(createFindingSchema),
    values,
    defaultValues: {
      name: '',
      analysis: '',
      date: '' as any,
      description: '',
      informationAssetId: '' as any,
      ruleId: '' as any,
      sourceFieldId: '' as any,
      status: '' as any,
    },
  });

  const onSubmit = (data: CreateFindingRequest) => {
    createMessageQuery.mutate(data);
  };

  const sourceFieldId = useWatch({
    control: form.control,
    name: 'sourceFieldId',
  });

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
                  <Input placeholder="Hallazgo 1..." {...field} />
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
                <FormLabel>Descripción</FormLabel>
                <FormControl>
                  <Textarea placeholder="Descripción" {...field} />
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
                <FormLabel>Activo</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<InformationAsset>
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getInformationAssets(s))}
                    onDataChange={(n) => {
                      field.onChange(n?.id);
                    }}
                    queryParamName={'name'}
                    initialValue={data?.informationAsset}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="sourceFieldId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Campo</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<SourceFieldRelations>
                    dataLabelFn={s => `${s.source.name} ==> ${s.name}`}
                    fetchFn={s => unwrapApiResponsePromise(getSourceFields(s))}
                    onDataChange={(n) => {
                      field.onChange(n?.id);
                    }}
                    queryParamName={'name'}
                    //@ts-ignore
                    initialValue={data?.sourceField}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="ruleId"
            render={({ field }) => {
              return (
                <FormItem>
                  <FormLabel>Regla del campo</FormLabel>
                  <FormControl>
                    {sourceFieldId ? (
                      <ComboboxSearchOne<Rule>
                        dataLabel="name"
                        fetchFn={s => unwrapApiResponsePromise(getRules(s))}
                        onDataChange={(n) => {
                          field.onChange(n?.id);
                        }}
                        queryParamName={'name'}
                        initialValue={data?.rule}
                        extraQueryParams={{
                          sourceFieldId: form.getValues().sourceFieldId,
                          type: 'DIAGNOSIS'
                        }}
                      />
                    ) : <p>Selecciona un campo activo primero</p>}
                  </FormControl>
                  <FormMessage />
                </FormItem>
              );
            }}
          />

          <FormField
            control={form.control}
            name="analysis"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Análisis</FormLabel>
                <FormControl>
                  <Textarea {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="date"
            render={({ field }) => (
              <FormItem className="mx-auto">
                <FormLabel>Fecha</FormLabel>
                <FormControl>
                  <DatePicker field={field} />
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
                  <Dropdown
                    field={field}
                    label="Estado"
                    labels={{
                      INACTIVE: 'Inactivo',
                      ACTIVE: 'Activo',
                    }}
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