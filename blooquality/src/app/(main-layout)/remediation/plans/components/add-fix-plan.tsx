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
import { Textarea } from '@/components/ui/textarea';
import {
  type CreateFixPlanRequest,
  createFixPlanSchema,
  type FixPlanRelations,
} from '@/lib/schema/plans/fix-plans';
import { Dropdown } from '@/components/shared/internal-forms/dropdown';
import { FixPlanActionLabels, FixPlanPriorityLabels } from '@/constants/enums';
import { ComboboxSearchOne } from '@/components/ui/combobox-search';
import type { Finding } from '@/lib/schema/diagnosis/finding';
import type { Rule } from '@/lib/schema/rules/rule';
import { Input } from '@/components/ui/input';
import { createPlan, editPlan } from '../actions/plan-actions';
import { getRules } from '@/app/(main-layout)/rules/(rules)/actions/rule-actions';
import { getFindings } from '@/app/(main-layout)/diagnosis/findings/actions/findings-actions';
import { unwrapApiResponsePromise } from '@/lib/api';
import type { ApiException } from '@/lib/schema/api-types';

export function AddFixPlan({
  data,
  className,
  onDataSuccess,
}: React.ComponentProps<'div'> & AddDataProps<FixPlanRelations>) {
  const queryClient = useQueryClient();
  const createGlossaryQuery = useMutation<
    FixPlanRelations,
    ApiException,
    CreateFixPlanRequest
  >({
    mutationKey: ['create', 'fix-plan'],
    mutationFn: async (formData: CreateFixPlanRequest) => {
      if (data) {
        return unwrapApiResponsePromise(editPlan(data.id, formData))
      } else {
        return unwrapApiResponsePromise(createPlan(formData))
      }
    },
    onSuccess: (d) => {
      queryClient.invalidateQueries({ queryKey: ['fix-plan'], exact: false });
      if (data) {
        toast.warning(`Se ha editado correctamente`);
      } else {
        toast.success(`Se ha creado correctamente`);
      }
      onDataSuccess(d);
    },
    onError: async (_e) => {
      toast.error(
        `Ha ocurrido un error al crear los datos`,
      );
    },
  });

  let values: CreateFixPlanRequest | undefined;
  if (data) {
    values = {
      ...data,
      fixRuleId: data.fixRule.id,
      findingId: data.finding.id,
      comments: data.comments ?? undefined
    };
  }
  const form = useForm<CreateFixPlanRequest>({
    resolver: zodResolver(createFixPlanSchema),
    values,
    //If no default values are set, React is going to throw an error because data could undefined
    defaultValues: {
      actionType: '' as any,
      comments: '',
      findingId: '' as any,
      fixRuleId: '' as any,
      priority: '' as any,
      qualityManager: '',
    },
  });
  const onSubmit = (data: CreateFixPlanRequest) => {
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
            name="findingId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Hallazgo</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<Finding>
                    onDataChange={(d) => field.onChange(d?.id)}
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getFindings(s))}
                    queryParamName="name"
                    initialValue={data?.finding}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <FormField
            control={form.control}
            name="fixRuleId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Regla de remediación</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<Rule>
                    onDataChange={(d) => field.onChange(d?.id)}
                    dataLabel="name"
                    fetchFn={s => unwrapApiResponsePromise(getRules(s))}
                    queryParamName="id"
                    initialValue={data?.fixRule}
                    extraQueryParams={{type: 'REMEDIATION' }}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <FormField
            control={form.control}
            name="actionType"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Tipo de acción</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Acción"
                    labels={FixPlanActionLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="qualityManager"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Responsable calidad</FormLabel>
                <FormControl>
                  <Input placeholder="Juan..." {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="priority"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Prioridad</FormLabel>
                <FormControl>
                  <Dropdown field={field} label='Prioridad' labels={FixPlanPriorityLabels}/>
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="comments"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Comentarios</FormLabel>
                <FormControl>
                  <Textarea placeholder='Extra...' {...field}/>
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
