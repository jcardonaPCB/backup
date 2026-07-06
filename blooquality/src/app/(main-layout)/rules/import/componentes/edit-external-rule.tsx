'use client'
import type { SourceFieldRelations } from "@/lib/schema/parametization/source-field";
import { Button } from "@/components/ui/button";
import { ComboboxSearch } from "@/components/ui/combobox-search";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form";
import type { ExternalRule, ExternalRuleRequest } from "@/lib/schema/external-rules";
import type { ImportedRule } from "@/lib/schema/import-rule";
import { useForm } from "react-hook-form";
import { editImportedRule, getImportedRule } from "../actions/external-rule";
import { toast } from "sonner";
import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { LucidePencil } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mirage } from "@/components/ui/mirage";
import { getSourceFields } from "@/app/(main-layout)/parameterization/source-fields/actions/source-fields-actions";
import { unwrapApiResponsePromise } from "@/lib/api";
import type { ApiException } from "@/lib/schema/api-types";



export function EditExternalRule({ importedRule, className }: { importedRule: ExternalRule } & React.ComponentPropsWithoutRef<'div'>) {
  const [open, setOpen] = useState(false)
  const queryClient = useQueryClient()
  const rId = importedRule.id

  const { data, isLoading, isError } = useQuery<ImportedRule[], ApiException>({
    queryKey: ["import", rId],
    queryFn: () => unwrapApiResponsePromise(getImportedRule(rId)),
    enabled: open
  })

  const mutation = useMutation({
    mutationKey: ["mutate", "import", rId],
    mutationFn: (data: ExternalRuleRequest)=> editImportedRule(data, rId),
    onSuccess: ()=> {
      toast.success(`Se ha editado correctamente`)
      queryClient.invalidateQueries({queryKey: ["import", rId]})
      setOpen(false)
    }
  })

  const form = useForm<ExternalRuleRequest>({
    defaultValues: {
      sfIds: data?.map(s => s.sf.id)
    }
  })
  
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size={'icon'} variant={'outline'}><LucidePencil /></Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Importar una regla</DialogTitle>
        </DialogHeader>
        <div className={className}>
          {isLoading && <Mirage size={50} speed={2.5} />}
          {isError && <p>Ha ocurrido un error</p>}
          {data &&
            <Form {...form}>
              <form
                onSubmit={form.handleSubmit(data => {mutation.mutate(data)})}
                className="grid md:grid-cols-2 grid-cols-1 gap-3"
              >

                <FormField
                  control={form.control}
                  name="sfIds"
                  render={({ field }) => (
                    <FormItem className='md:col-span-2'>
                      <FormLabel>Campos activos</FormLabel>
                      <FormControl>
                        <ComboboxSearch<SourceFieldRelations>
                          dataLabel="name"
                          dataLabelFn={s => `${s.source.name} ==> ${s.name}`}
                          fetchFn={s => unwrapApiResponsePromise(getSourceFields(s))}
                          onDataChange={(n) => {
                            field.onChange(n.map(s => s.id));
                          }}
                          queryParamName={'name'}
                          // @ts-ignore
                          values={data.map(s => s.sf)}
                        />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <Button type="submit" disabled={mutation.isPending} className='md:col-span-2'>
                  Editar
                </Button>
              </form>
            </Form>
          }
        </div>
      </DialogContent>
    </Dialog>

  )
}