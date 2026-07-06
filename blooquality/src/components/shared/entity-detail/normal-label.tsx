import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

export function NormalLabel<T>({label, value, k, className}: {label: string; value: any; k: keyof T, className?: string}){
  if(!value){
    return null
  }
  let val: any
  if(k === 'createdAt' || k === 'updatedAt'){
    val = new Date(value).toLocaleDateString()
  }else{
    val = value
  }
  return (
    <div className={cn("flex flex-col gap-1", className)}>
      <Label className="text-lg font-semibold" htmlFor={String(k)}>
        {label}
      </Label>
      <span id={String(k)} className="font-light">
        {String(val) ?? 'N/A'}
      </span>
    </div>
  );
}