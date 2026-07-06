
import { Label } from "@/components/ui/label";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { LucideArrowBigDownDash } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import type { NotebookConfig } from "../actions/proxy-request";
import { useId } from "react";

export function JobSummary({ config }: { config: NotebookConfig }) {
  const sourceLabel = useId()
  const ruleNumberLabel = useId()

  return (
    <div className="grid md:grid-cols-2 grid-cols-1 gap-3">
      <div className="flex flex-col gap-2">
        <Label htmlFor={sourceLabel} className="font-bold">
          Tabla de la fuente:
        </Label>
        <span id={sourceLabel}>{config.sources[0].sourceTable}</span>
      </div>

      <div className="flex flex-col gap-2">
        <Label htmlFor={ruleNumberLabel} className="font-bold">
          Reglas aplicadas a la fuente
        </Label>
        <span id={ruleNumberLabel}>{config.sources[0].rules.length}</span>
      </div>


      <Collapsible defaultOpen={true} className="md:col-span-2">
        <CollapsibleTrigger asChild>
          <Button size="sm" variant={'outline'} title="Abrir" type="button" className='cursor-pointer mx-auto'>
            Campos <LucideArrowBigDownDash />
          </Button>
        </CollapsibleTrigger>
        <CollapsibleContent className="pt-3">
          <ScrollArea className='w-full h-40 p-2 border rounded-2xl'>
            {config.sources[0].fields.map(f => (
              <div
                className="rounded-md border px-4 py-3 font-mono text-sm flex justify-between items-center gap-2 mt-2"
                key={f.name}
              >
                <span>{f.name} == {f.internalType} == reglas aplicadas: {f.rules.length}</span>
              </div>
            ))}
          </ScrollArea>
        </CollapsibleContent>
      </Collapsible>
    </div>
  )
}