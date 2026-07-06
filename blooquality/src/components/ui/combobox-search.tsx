/** biome-ignore-all lint/correctness/useExhaustiveDependencies: If added causes infinite recursion so ignore it */
'use client';

import { ChevronsUpDown, LucideTrash2 } from 'lucide-react';
import { Button } from './button';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from './command';
import { Popover, PopoverContent, PopoverTrigger } from './popover';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useDebouncedValue } from '@/hooks/use-debounce';
import {
  Collapsible,
  CollapsibleTrigger,
  CollapsibleContent,
} from './collapsible';
import { Mirage } from './mirage';
import { toast } from 'sonner';
import type { UUID } from 'node:crypto';
import type { PaginatedResult } from '@/lib/schema/types';
import { ScrollArea } from './scroll-area';

type ComboboxSearchProps<T> = {
  fetchFn: (params: URLSearchParams) => Promise<T> | Promise<PaginatedResult<T>>
  queryParamName: string;
  values?: T[];
  dataLabel: keyof T;
  dataLabelFn?: (d: T)=> string // Update on the component, this allows to setup a better representation instead of just the key, the upper field is going to be keep for compatibility meanwhile
  onDataChange: (n: T[]) => void;
  extraQueryParams?: Partial<Record<any, any>>
};

export function ComboboxSearch<T extends { id: string | UUID | number }>({
  fetchFn,
  queryParamName,
  values,
  dataLabel,
  onDataChange,
  dataLabelFn, 
  extraQueryParams
}: ComboboxSearchProps<T>) {
  const [search, setSearch] = useState('');
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<T[]>(values ?? []);
  const [collapsibleOpen, setCollapsibleOpen] = useState(true);
  const debouncedInput = useDebouncedValue(search);
  const searchQuery = useQuery<T[]>({
    queryKey: [fetchFn.name, debouncedInput, extraQueryParams],
    queryFn: async () => {
      const res = await fetchFn(new URLSearchParams({ [queryParamName]: debouncedInput, ...extraQueryParams }))
      //This means the res is an instance of T[]
      if (Array.isArray(res)) {
        return res;
      } else {
        //@ts-ignore Instance of Paginated 
        return res.data;
      }
    },
  });

  useEffect(() => {
    if (searchQuery.isError) {
      toast.error(`Error al obtener datos`);
    }
  }, [searchQuery.isError]);
  useEffect(() => {
    onDataChange(data);
  }, [data]);

  if (searchQuery.isError) {
    return <p>Ocurrió un error al obtener los datos</p>;
  }

  const onItemSelect = (d: T) => {
    const exists = data.find((e) => e.id === d.id);
    if (exists) return;
    setData((old) => [...old, d]);
    setOpen(false);
  };

  const onItemDelete = (d: T) => {
    setData((old) => old.filter((e) => e.id !== d.id));
  };
  return (
    <div className="flex flex-col items-center justify-center gap-3">
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <Button
            variant="outline"
            // biome-ignore lint/a11y/useSemanticElements: not applicable
            role="combobox"
            aria-expanded={open}
            className="w-full justify-between overflow-hidden"
          >
            Selecciona
            <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-full p-0">
          {/* Fix for dynamic elements, ref: https://github.com/pacocoursey/cmdk/issues/267#issuecomment-2507552449*/}
          <Command shouldFilter={searchQuery.isLoading} className='w-full'>
            <CommandInput
              placeholder="Buscar..."
              value={search}
              onValueChange={setSearch}
            />
            <CommandList className='w-full'>
              <CommandEmpty>
                {searchQuery.isLoading ? (
                  <div className="flex flex-col items-center ">
                    <Mirage size={50} speed={2.5} />
                  </div>
                ) : (
                  'No hay resultados'
                )}
              </CommandEmpty>
              {searchQuery.data && (
                <CommandGroup key={searchQuery.dataUpdatedAt}>
                  {searchQuery.data.map((i: T) => (
                    <CommandItem
                      key={i.id}
                      value={String(i.id)}
                      onSelect={() => onItemSelect(i)}
                    >
                      {dataLabelFn? dataLabelFn(i) : String(i[dataLabel])}
                    </CommandItem>
                  ))}
                </CommandGroup>
              )}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>

      {data.length > 0 && (
        <Collapsible
          open={collapsibleOpen}
          onOpenChange={setCollapsibleOpen}
          className="space-y-2 w-full"
        >
          <div className="flex items-center justify-center space-x-4 px-4">
            <CollapsibleTrigger asChild>
              <Button size="sm" variant={'outline'} title="Abrir" type="button" className='cursor-pointer'>
                {collapsibleOpen ? 'Ocultar': 'Mostrar todos'}
                <ChevronsUpDown className="h-4 w-4" />
              </Button>
            </CollapsibleTrigger>
          </div>
          <CollapsibleContent>
            <ScrollArea className="h-[200px] w-full rounded-md border p-2">
              {data.map((i: T) => (
                <div
                  className="rounded-md border px-4 py-3 font-mono text-sm flex justify-between items-center gap-2 mt-2"
                  key={i.id}
                >
                  <span>{dataLabelFn? dataLabelFn(i) : String(i[dataLabel])}</span>
                  <Button
                    title="Eliminar filial"
                    variant={'outline'}
                    size={'icon'}
                    type="button"
                    onClick={() => onItemDelete(i)}
                  >
                    <LucideTrash2 />
                  </Button>
                </div>
              ))}
            </ScrollArea>
          </CollapsibleContent>
        </Collapsible>
      )}
    </div>
  );
}

type ComboboxSearchOneProps<T> = {
  fetchFn: (params: URLSearchParams) => Promise<T> | Promise<PaginatedResult<T>>;
  queryParamName: string;
  initialValue?: T;
  dataLabel: keyof T;
  extraQueryParams?: Partial<Record<any, any>>;
  onDataChange: (n: T | undefined) => void;
  disabled?: boolean
  dataLabelFn?: (d: T)=> string // Update on the component, this allows to setup a better representation instead of just the key, the upper field is going to be keep for compatibility meanwhile
};
export function ComboboxSearchOne<T extends { id: string | UUID | number }>({
  fetchFn,
  queryParamName,
  onDataChange,
  dataLabel,
  initialValue,
  extraQueryParams,
  dataLabelFn,
  disabled=false
}: ComboboxSearchOneProps<T>) {
  const [search, setSearch] = useState('');
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<T | undefined>(initialValue);
  const debouncedInput = useDebouncedValue(search);
  const searchQuery = useQuery<T[]>({
    queryKey: [fetchFn.name, debouncedInput, extraQueryParams],
    queryFn: async () => {
      const res = await fetchFn(new URLSearchParams({ [queryParamName]: debouncedInput, ...extraQueryParams}))
      //This means the res is an instance of T[]
      if (Array.isArray(res)) {
        return res;
      } else {
        //@ts-ignore Instance of Paginated
        return res.data;
      }
    },
    refetchOnMount: 'always'
  });

  useEffect(() => {
    if (searchQuery.isError) {
      toast.error(`Error al obtener datos`);
    }
  }, [searchQuery.isError]);
  useEffect(() => {
    onDataChange(data);
  }, [data]);

  if (searchQuery.isError) {
    return <p>Ocurrió un error al obtener los datos</p>;
  }

  const onItemSelect = (d: T) => {
    setData(d);
    setOpen(false);
  };
  return (
    <div className="flex flex-col items-center justify-center gap-3">
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild disabled={disabled}>
          <Button
            variant="outline"
            // biome-ignore lint/a11y/useSemanticElements: not applicable
            role="combobox"
            aria-expanded={open}
            className="w-[250px] justify-between overflow-hidden"
          >
            {data ? (dataLabelFn? dataLabelFn(data) : String(data[dataLabel])) : 'Selecciona'}
            <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-[200px] p-0">
          {/* Fix for dynamic elements, ref: https://github.com/pacocoursey/cmdk/issues/267#issuecomment-2507552449*/}
          <Command shouldFilter={searchQuery.isLoading}>
            <CommandInput
              placeholder="Buscar..."
              value={search}
              onValueChange={setSearch}
            />
            <CommandList>
              <CommandEmpty>
                {searchQuery.isLoading ? (
                  <div className="flex flex-col items-center ">
                    <Mirage size={50} speed={2.5} />
                  </div>
                ) : (
                  'No hay resultados'
                )}
              </CommandEmpty>
              {searchQuery.data && (
                <CommandGroup>
                  {searchQuery.data.map((i: T) => (
                    <CommandItem
                      key={i.id}
                      value={String(i.id)}
                      onSelect={() => onItemSelect(i)}
                    >
                      {dataLabelFn? dataLabelFn(i) : String(i[dataLabel])}
                    </CommandItem>
                  ))}
                </CommandGroup>
              )}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  );
}
