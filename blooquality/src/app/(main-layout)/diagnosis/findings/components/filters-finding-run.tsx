'use client'

import { _getFindingRunsSchema, type FindingRunsFilters } from '@/lib/schema/diagnosis/finding'
import type { FilterComponentProps } from '@/components/shared/crud-table/crud-table'
import { Button } from '@/components/ui/button'
import { Form, FormControl, FormField, FormItem, FormLabel } from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import { RuleDimensionLabels } from '@/constants/enums'
import { zodResolver } from '@hookform/resolvers/zod'
import { LucideFilterX, LucideListFilterPlus } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { ComboboxSearchOne } from '@/components/ui/combobox-search'
import { Dropdown } from '@/components/shared/internal-forms/dropdown'
import type { RuleRelations } from '@/lib/schema/rules/rule'
import type { SourceFieldRelations } from '@/lib/schema/parametization/source-field'
import { getRules } from '@/app/(main-layout)/rules/(rules)/actions/rule-actions'
import { getSourceFields } from '@/app/(main-layout)/parameterization/source-fields/actions/source-fields-actions'
import { unwrapApiResponsePromise } from '@/lib/api'

const sortByLabels: Record<string, string> = {
  date: 'Fecha de ejecución',
  rule: 'Regla',
  field: 'Campo',
  dimension: 'Dimensión',
}

const sortDirLabels: Record<string, string> = {
  desc: 'Descendente',
  asc: 'Ascendente',
}

export function FiltersFindingRun({
  columnFilters,
  setColumnFilters,
}: FilterComponentProps<FindingRunsFilters>) {
  const form = useForm<FindingRunsFilters>({
    resolver: zodResolver(_getFindingRunsSchema),
    values: columnFilters,
    defaultValues: {
      ruleId: undefined,
      sourceFieldId: undefined,
      dimension: undefined,
      dateFrom: '',
      dateTo: '',
      sortBy: 'date',
      sortDirection: 'desc',
    },
  })

  const onSubmit = (data: FindingRunsFilters) => {
    setColumnFilters(
      Object.fromEntries(
        Object.entries(data).filter(([, v]) => v != null && v !== ''),
      ) as FindingRunsFilters,
    )
  }

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="flex flex-col gap-3 min-w-64">

        <FormField
          control={form.control}
          name="ruleId"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Regla</FormLabel>
              <FormControl>
                <ComboboxSearchOne<RuleRelations>
                  dataLabel="name"
                  fetchFn={s => unwrapApiResponsePromise(getRules(s))}
                  queryParamName="name"
                  extraQueryParams={{ type: 'DIAGNOSIS' }}
                  onDataChange={n => field.onChange(n?.id ?? undefined)}
                />
              </FormControl>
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
                  dataLabel="name"
                  dataLabelFn={s => `${s.source.name} → ${s.name}`}
                  fetchFn={s => unwrapApiResponsePromise(getSourceFields(s))}
                  queryParamName="name"
                  onDataChange={n => field.onChange(n?.id ?? undefined)}
                />
              </FormControl>
            </FormItem>
          )}
        />

        <FormField
          control={form.control}
          name="dimension"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Dimensión</FormLabel>
              <FormControl>
                <Dropdown field={field} label="Dimensión" labels={RuleDimensionLabels} />
              </FormControl>
            </FormItem>
          )}
        />

        <div className="grid grid-cols-2 gap-2">
          <FormField
            control={form.control}
            name="dateFrom"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Desde</FormLabel>
                <FormControl>
                  <Input type="date" {...field} value={field.value ?? ''} />
                </FormControl>
              </FormItem>
            )}
          />
          <FormField
            control={form.control}
            name="dateTo"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Hasta</FormLabel>
                <FormControl>
                  <Input type="date" {...field} value={field.value ?? ''} />
                </FormControl>
              </FormItem>
            )}
          />
        </div>

        <FormField
          control={form.control}
          name="sortBy"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Ordenar por</FormLabel>
              <FormControl>
                <Dropdown field={field} label="Ordenar por" labels={sortByLabels} />
              </FormControl>
            </FormItem>
          )}
        />

        <FormField
          control={form.control}
          name="sortDirection"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Dirección</FormLabel>
              <FormControl>
                <Dropdown field={field} label="Dirección" labels={sortDirLabels} />
              </FormControl>
            </FormItem>
          )}
        />

        <div className="flex gap-1">
          <Button
            type="button"
            onClick={() => setColumnFilters({})}
            className="ml-auto"
            variant="destructive"
          >
            Limpiar <LucideFilterX />
          </Button>
          <Button type="submit" variant="outline">
            Filtrar <LucideListFilterPlus />
          </Button>
        </div>
      </form>
    </Form>
  )
}
