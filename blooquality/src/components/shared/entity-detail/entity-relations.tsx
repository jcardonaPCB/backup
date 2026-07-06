import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { ScrollArea } from "@/components/ui/scroll-area";
import { LucideArrowBigDown } from "lucide-react";

type EntityRelationsProps<T> = { 
  values: T[]
  label: string
  labelKey: keyof T
}

export function EntityRelations<T extends {id: any}>({ values, label, labelKey, className }: EntityRelationsProps<T> & React.ComponentProps<'div'>) {
  if(values.length === 0)
    return null
  return (
    <Collapsible className={className} defaultOpen={true}>
      <CollapsibleTrigger asChild>
        <Button size="sm" variant={'outline'} title="Abrir" type="button" className='cursor-pointer mx-auto'>
          {label} <LucideArrowBigDown />
        </Button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <ScrollArea className='w-full h-40 p-2 border rounded-2xl'>
          {values.map((u: T) => (
          <div
            className="rounded-md border px-4 py-3 font-mono text-sm flex justify-between items-center gap-2 mt-2"
            key={u.id}
          >
            <span>{String(u[labelKey])}</span>
          </div>
        ))}
        </ScrollArea>
      </CollapsibleContent>
    </Collapsible>
  );
}