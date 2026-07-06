'use client';
import type { PaginatedResult } from '@/lib/schema/types';
import { DataTable, type DataTableHandle } from '@/components/ui/data-table';
import { cn } from '@/lib/utils';
import { useQuery } from '@tanstack/react-query';
import type {
  ColumnDef,
  PaginationState,
} from '@tanstack/react-table';
import type React from 'react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import { AddDataDialog, type AddDialogHandle } from './add-data-dialog';
import {
  DeleteDataDialog,
  type DeleteDialogHandle,
} from './delete-data-dialog';
import {
  type DetailComponent,
  DetailDataDialog,
  type DetailDialogHandle,
} from './detail-data-dialog';
import { Button } from '@/components/ui/button';
import { LucideEdit3, LucideFilter, LucidePlus, LucideTrash2 } from 'lucide-react';
import { mergeRefs } from 'react-merge-refs';
import type { createDataTableStore } from './crud-table-store';
import type { HTTPError } from 'ky';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover';
import { Loader } from '@/components/ui/loader';
import type { UUID } from 'node:crypto';
import type { ApiResponse } from '@/lib/handler/api-exception-handler';

export type AddComponentType<T> = (a: AddDataProps<T>) => React.ReactNode;
export type AddDataProps<T> = {
  onDataSuccess: (data: T) => void;
  onDataError: (err: Error) => void;
  data?: T;
};

export type FilterComponentProps<TFilters> = {
  setColumnFilters: (f: TFilters) => void
  columnFilters?: TFilters
}
type FilterComponentType<TFilters> = (props: FilterComponentProps<TFilters>) => React.ReactNode;

type CrudAllow = {
  edit: boolean;
  create: boolean;
  delete: boolean;
};
type DetailCrudTable<T> = {
  detailMessage?: string;
  detailComponent?: DetailComponent<T>;
};

type CrudTableMessages<T> = {
  addMessage?: string;
  editMessage?: (s: T) => string;
  deleteMessage?: (s: T) => string;
};

type CrudTableProps<T, TFilters> = {
  addData?: AddComponentType<T>;
  columns: ColumnDef<T>[];
  dataKey: string;
  fetchFn: (params: URLSearchParams) => Promise<ApiResponse<T>>
  deleteFn?: (params: any) => Promise<any>
  allow?: Partial<CrudAllow>;
  store?: ReturnType<typeof createDataTableStore<T>>;
  filterComponent?: FilterComponentType<TFilters>;
  refData?: React.RefObject<DataTableHandle | null>;
} & DetailCrudTable<T> &
  CrudTableMessages<T> &
  React.ComponentProps<'div'>;

export function CrudTable<T extends { id: number } | {id: UUID}, TFilters>({
  className,
  columns,
  addData,
  dataKey,
  fetchFn,
  addMessage = '',
  deleteMessage = () => '',
  editMessage = () => '',
  allow = { create: true, delete: true, edit: true},
  detailMessage = '',
  detailComponent,
  store,
  filterComponent,
  refData,
  deleteFn = () => Promise.resolve({})
}: CrudTableProps<T, TFilters>) {
  const [pagination, setPagination] = useState<PaginationState>({
    pageIndex: 0,
    pageSize: 10,
  });
  const [columnFilters, setColumnFilters] = useState<TFilters>();
  const [filterOpen, setFilterOpen] = useState(false)

  const dataQuery = useQuery<unknown, HTTPError, PaginatedResult<T>>({
    queryKey: [dataKey, pagination, columnFilters],
    queryFn: async () => {
      const query = new URLSearchParams({
        page: pagination.pageIndex.toString(),
        size: pagination.pageSize.toString(),
        ...columnFilters
      });
      const res = await fetchFn(query);
      if (!res.ok){
        throw res.error
      }
      return res.data
    },
  });

  useEffect(() => {
    if (dataQuery.isError) {
      toast.error(
        `Ha ocurrido un error al obtener los datos: ${dataQuery.error.message}`,
      );
    }
  }, [dataQuery.isError]);

  useEffect(()=> {
    setFilterOpen(false)
  },[columnFilters])

  const internalColumns = useMemo(() => {
    return [
      ...columns,
      {
        id: 'actions',
        cell: ({ row }) => {
          return (
            <TableActions
              data={row.original}
              allow={allow}
              editRef={editDialogRef}
              deleteRef={deleteDialogRef}
            />
          );
        },
      },
    ];
  }, []);

  // TODO since react 19 forwardRef is not necessary and is going to be deprecated, change it
  const detailDialogRef = useRef<DetailDialogHandle<T>>(null);
  const addDialogRef = useRef<AddDialogHandle<T>>(null);
  const editDialogRef = useRef<AddDialogHandle<T>>(null);
  const deleteDialogRef = useRef<DeleteDialogHandle<T>>(null);

  if(dataQuery.isError){
    throw dataQuery.error
  }

  if(dataQuery.isLoading){
    return <Loader/>
  }

  return (
    <div className={cn('w-full flex flex-col items-center gap-4', className)}>

      {dataQuery.isSuccess && dataQuery.data && (
        <>
          {(allow.create || allow.edit) && (
            <AddDataDialog
              addComponent={addData}
              title={addMessage}
              editTitle={editMessage}
              ref={mergeRefs([addDialogRef, editDialogRef])}
            />
          )}
          {detailComponent && (
            <DetailDataDialog
              title={detailMessage}
              detailComponent={detailComponent}
              ref={detailDialogRef}
            />
          )}
          {allow.delete && (
            <DeleteDataDialog
              dataKey={dataKey}
              message={deleteMessage}
              deleteFn={deleteFn}
              ref={deleteDialogRef}
            />
          )}

          {/* Table controls */}
          <div className="flex w-full gap-2">
            {filterComponent && (
              <Popover open={filterOpen} onOpenChange={setFilterOpen} modal>
                <PopoverTrigger asChild className='ml-auto'>
                  <Button
                    title="Filtros"
                    className="cursor-pointer"
                    variant={Object.entries(columnFilters ?? {}).length > 0 ? 'default' : 'outline'}
                  >
                    Buscar <LucideFilter />
                  </Button>
                </PopoverTrigger>
                <PopoverContent className='overflow-y-auto max-h-[60vh] h-fit'>
                  {filterComponent({columnFilters, setColumnFilters})}
                </PopoverContent>
              </Popover>
            )}
            {allow.create && (
              <Button
                title="Añadir"
                onClick={() => addDialogRef.current?.open()}
                variant={'outline'}
                className="self-start cursor-pointer"
              >
                Añadir <LucidePlus />
              </Button>
            )}
            
          </div>
          <DataTable
            columns={internalColumns}
            data={dataQuery.data.data}
            className="w-full flex flex-col gap-4 h-full"
            page={pagination.pageIndex}
            pageSize={pagination.pageSize}
            pageCount={Math.ceil(dataQuery.data.total / pagination.pageSize)}
            onManualPaginationChange={setPagination}
            onRowClick={
              detailComponent
                ? (s) => detailDialogRef.current?.open(s)
                : undefined
            }
            store={store}
            ref={refData as any} // Silence the linter meanwhile a fix is found, the functionality works tho
          />
        </>
      )}
    </div>
  );
}

function TableActions<T extends { id: number } | {id: UUID}>({
  allow,
  editRef,
  deleteRef,
  data,
}: {
  allow: Partial<CrudAllow>;
  editRef: React.RefObject<AddDialogHandle<T> | null>;
  deleteRef: React.RefObject<DeleteDialogHandle<T> | null>;
  data: T;
}) {
  return (
    <div className="flex gap-2">
      {allow.edit && (
        <Button
          className="cursor-pointer"
          title="Editar"
          size={'icon'}
          onClick={(e) => {
            e.stopPropagation();
            editRef.current?.open(data);
          }}
        >
          <LucideEdit3 />
        </Button>
      )}
      {allow.delete && (
        <Button
          className="cursor-pointer"
          title="Eliminar"
          size={'icon'}
          onClick={(e) => {
            e.stopPropagation();
            deleteRef.current?.open(data);
          }}
          variant={'destructive'}
        >
          <LucideTrash2 />
        </Button>
      )}
    </div>
  );
}
