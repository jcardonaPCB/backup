'use client'
import { type NotebookConfig, runJob, type JobRequest, getJobConfig } from "../actions/proxy-request";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form";
import type { Source } from "@/lib/schema/parametization/source";
import { ComboboxSearchOne } from "@/components/ui/combobox-search";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import z from "zod";
import { getSources } from "../../parameterization/sources/actions/source-actions";
import { useMutation, useQuery } from "@tanstack/react-query";
import type { RunType } from "./run-job";
import { JobSummary } from "./job-summary";
import { Helix } from "@/components/ui/helix";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { LucideBadgePlus } from "lucide-react";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { unwrapApiResponsePromise } from "@/lib/api";
import type { ApiException } from "@/lib/schema/api-types";
import type { JobSubmitResponse } from "@/lib/schema/config/pyspark";

export function JobFormDialog({ run }: { run: RunType }) {
  const [open, setIsOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button className="ml-auto">
          Nuevo <LucideBadgePlus />
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Ejecutar proceso</DialogTitle>
          <hr />
          <JobForm run={run} onSubmitted={setIsOpen} />
        </DialogHeader>
      </DialogContent>
    </Dialog>
  )
}
function JobForm({ run, onSubmitted }: { run: RunType; onSubmitted: (b: boolean) => void }) {
  // This is when is reviewing the info coming from the backend, only makes sense on rem or diag
  const [isChecked, setIsChecked] = useState(run === 'PROFILING')
  const form = useForm<JobRequest>({
    resolver: zodResolver(z.object({
      sourceId: z.number({ message: "Se requiere una fuente" }).positive()
    }))
  });
  const router = useRouter()
  const sourceId = useWatch({ control: form.control, name: 'sourceId' })

  const summaryQuery = useQuery<NotebookConfig, ApiException>({
    queryKey: ['job-summary', sourceId],
    enabled: false,
    queryFn: async () => unwrapApiResponsePromise(getJobConfig(sourceId, run))
  })

  const submitConfig = useMutation<JobSubmitResponse, ApiException, JobRequest>({
    mutationKey: ["run-job", sourceId],
    mutationFn: (data: JobRequest) => unwrapApiResponsePromise(runJob(data, run)),
    onSuccess: async () => {
      toast.success(`Correcto, se ha encolado el trabajo`)
      router.refresh()
    },
    onError: (err) => {
      switch(err.code){
        case "NOT_FOUND": {
          toast.warning("No existe esa fuente")
          break
        }
        case "JOB_BAD_CONFIG_NO_RULES":{
          toast.warning("La fuente no tiene ninguna regla asociada")
          break
        }
        case "JOB_ALREADY_RUNNING": {
          toast.warning(`Ya existe un trabajo corriendo con esa fuente`)
          break
        }
        default: {
          toast.error("Error desconocido al encolar trabajo")
        }
      }
    }
  })

  const sendJob = async (data: JobRequest) => {
    if (isChecked) {
      await submitConfig.mutateAsync(data)
      onSubmitted(false)
    } else {
      await summaryQuery.refetch()
      setIsChecked(true)
    }
  }

  return (
    <div className="flex gap-4 items-center flex-col">
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(sendJob)}
          className="flex flex-col gap-5 w-fit"
        >
          <FormField
            control={form.control}
            name="sourceId"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Fuente</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<Source>
                    fetchFn={s => unwrapApiResponsePromise(getSources(s))}
                    onDataChange={(s) => field.onChange(s?.id)}
                    queryParamName={'name'}
                    dataLabel={'name'}
                    disabled={field.disabled}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <Button type="submit" variant={isChecked ? 'default' : 'outline'} disabled={submitConfig.isPending}>
            {
              run === 'PROFILING' ? 'Perfilar' : run === 'DIAGNOSIS' ? 'Diagnósticar' : 'Remediar'
            }
          </Button>
        </form>
      </Form>
      {
        summaryQuery.isError && <p>Ha ocurrido un error al generar el resumen del trabajo</p>
      }
      {
        summaryQuery.isSuccess && summaryQuery.data && <JobSummary config={summaryQuery.data} />
      }
      {
        summaryQuery.isLoading && <div className="w-full flex flex-col items-center">
          <Helix size={45} speed={2} />
        </div>
      }



    </div>
  );
}

