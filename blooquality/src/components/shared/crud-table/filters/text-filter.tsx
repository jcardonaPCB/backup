import { Input } from "@/components/ui/input";
import { useDebouncedValue } from "@/hooks/use-debounce";
import type { Column } from "@tanstack/react-table";
import { useEffect, useState } from "react";

export function ColumnTextFilter<TData>({className,column, placeholder}:React.ComponentProps<'input'> & {column: Column<TData, unknown>; placeholder?: string}) {
  const [inputValue, setInputValue] = useState((column.getFilterValue() ?? '') as string);

  const debouncedInput = useDebouncedValue(inputValue);

  useEffect(() => {
    column.setFilterValue(debouncedInput);
  }, [debouncedInput, column]);

  return (
    <Input
      className={className}
      type="text"
      value={inputValue}
      onChange={(e) => setInputValue(e.target.value)}
      placeholder={placeholder}
    />
  );
}
