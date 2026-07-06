import {
  type ColumnDef,
  type ColumnFiltersState,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getGroupedRowModel,
  type PaginationState,
  type Table as TableType,
  useReactTable,
} from '@tanstack/react-table';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from './table';
import {
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
} from 'lucide-react';
import { Button } from './button';
import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useState,
} from 'react';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from './select';
import React from 'react';
import type { createDataTableStore } from '../shared/crud-table/crud-table-store';

export type DataTableHandle = {
  clearSelection: () => void;
};
type ManualPaginationProps = {
  page: number;
  pageSize: number
  pageCount: number;
  onManualPaginationChange: (p: PaginationState) => void;
};

type DataTableProps<TData, TValue> = {
  columns: ColumnDef<TData, TValue>[];
  data: TData[];
  onRowClick?: (row: TData) => void;
  groupBy?: string;
  store?: ReturnType<typeof createDataTableStore<TData>>;
  ref: React.RefObject<DataTableHandle>
} & ManualPaginationProps &
  React.ComponentProps<'div'>;

export function DataTable<TData, TValue>({
  columns,
  data,
  className,
  onRowClick,
  groupBy,
  page,
  pageSize,
  pageCount,
  onManualPaginationChange,
  store,
  ref
}: DataTableProps<TData, TValue>) {
  // fix (Temporal) for error: https://github.com/TanStack/table/issues/5026
  const [isMounted, setIsMounted] = useState(false);
  useLayoutEffect(() => {
    setIsMounted(true);
  }, []);

  const [pagination, setPagination] = useState<PaginationState>({
    pageIndex: page ?? 0,
    pageSize: pageSize ?? 10,
  });

  const [columnFilters, setColumnFilters] = useState<ColumnFiltersState>([]);

  const [rowSelection, setRowSelection] = useState({});

  useImperativeHandle<DataTableHandle, DataTableHandle>(ref, () => ({
    clearSelection: ()=> {
      setRowSelection({})
    }
  }),[]);

  useEffect(() => {
    store
      ?.getState()
      .setSelection(table.getSelectedRowModel().rows.map((r) => r.original));
  }, [rowSelection]);

  useEffect(() => {
    onManualPaginationChange(pagination);
  }, [pagination]);

  const table = useReactTable({
    data,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getGroupedRowModel: getGroupedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    state: {
      pagination,
      columnFilters,
      rowSelection,
    },
    pageCount,
    manualPagination: true,
    manualFiltering: true,
    enableRowSelection: true,
    onRowSelectionChange: setRowSelection,
    onColumnFiltersChange: setColumnFilters,
    onPaginationChange: setPagination,
  });

  useEffect(() => {
    if (groupBy) {
      table.setGrouping([groupBy]);
      table.getColumn(groupBy)?.toggleVisibility(false);
    }
  }, []);
  // fix (temporal) for error: https://github.com/TanStack/table/issues/5026
  if (!isMounted) return null;

  return (
    <div className={className}>
      <Table>
        <TableHeader>
          {table.getHeaderGroups().map((headerGroup) => (
            <TableRow key={headerGroup.id}>
              {headerGroup.headers.map((header) => {
                return (
                  <TableHead key={header.id} className='px-4'>
                    {header.isPlaceholder ? null : (
                      <div className="flex flex-col gap-1 pb-2">
                        {flexRender(
                          header.column.columnDef.header,
                          header.getContext(),
                        )}
                        {header.column.getCanFilter() &&
                        header.column.columnDef.meta?.filterComponent
                          ? header.column.columnDef.meta.filterComponent(
                              header.column,
                            )
                          : null}
                      </div>
                    )}
                  </TableHead>
                );
              })}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows?.length ? (
            table.getRowModel().rows.map((row) => {
              if (row.getIsGrouped()) {
                const k = row.getValue(groupBy ?? '') as any;
                return (
                  <React.Fragment key={k}>
                    {k !== '' && (
                      <TableRow key={k}>
                        <TableCell className="font-semibold text-lg bg-accent-foreground text-accent">
                          {row.renderValue(groupBy ?? '')}
                        </TableCell>
                      </TableRow>
                    )}
                    {row.subRows.map((subRow) => (
                      <TableRow
                        key={subRow.id}
                        data-state={subRow.getIsSelected() && 'selected'}
                        className={`${onRowClick !== undefined ? 'cursor-pointer' : ''}`}
                        onClick={() => onRowClick?.(subRow.original)}
                      >
                        {subRow.getVisibleCells().map((cell) => (
                          <TableCell key={cell.id}>
                            {flexRender(
                              cell.column.columnDef.cell,
                              cell.getContext(),
                            )}
                          </TableCell>
                        ))}
                      </TableRow>
                    ))}
                  </React.Fragment>
                );
              } else {
                return (
                  <TableRow
                    key={row.id}
                    data-state={row.getIsSelected() && 'selected'}
                    className={`${onRowClick !== undefined ? 'cursor-pointer' : ''}`}
                    onClick={() => onRowClick?.(row.original)}
                  >
                    {row.getVisibleCells().map((cell) => (
                      <TableCell key={cell.id} className='md:px-4 max-w-80'>
                        <div className='break-all line-clamp-2 whitespace-break-spaces [hyphens:auto]'>
                          {flexRender(
                            cell.column.columnDef.cell,
                            cell.getContext(),
                          )}
                        </div>
                      </TableCell>
                    ))}
                  </TableRow>
                );
              }
            })
          ) : (
            <TableRow>
              <TableCell colSpan={columns.length} className="h-24 text-center">
                No hay resultados.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
      <TablePagination
        table={table}
        className="w-full flex flex-col items-center mt-auto"
      />
    </div>
  );
}

function TablePagination<TData>({
  table,
  className,
}: React.ComponentProps<'div'> & { table: TableType<TData> }) {
  return (
    <div className={className}>
      <div className="flex items-center space-x-6 lg:space-x-8">
        <div className="flex items-center space-x-2">
          <p className="text-sm font-medium">Registros por página</p>
          <Select
            value={`${table.getState().pagination.pageSize}`}
            onValueChange={(value) => {
              table.setPageSize(Number(value));
            }}
            disabled={table.getRowCount() < 10}
          >
            <SelectTrigger className="h-8 w-[70px]">
              <SelectValue placeholder={table.getState().pagination.pageSize} />
            </SelectTrigger>
            <SelectContent side="top">
              {[10, 20, 30, 40, 50].map((pageSize) => (
                <SelectItem key={pageSize} value={`${pageSize}`}>
                  {pageSize}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex w-[100px] items-center justify-center text-sm font-medium">
          Página {table.getState().pagination.pageIndex + 1} de{' '}
          {table.getPageCount()}
        </div>
        <div className="flex items-center space-x-2">
          <Button
            variant="outline"
            className="hidden h-8 w-8 p-0 lg:flex"
            onClick={() => table.setPageIndex(0)}
            disabled={!table.getCanPreviousPage()}
            title="Primera página"
            size="icon"
          >
            <ChevronsLeft />
          </Button>
          <Button
            variant="outline"
            className="h-8 w-8 p-0"
            onClick={() => table.previousPage()}
            disabled={!table.getCanPreviousPage()}
            title="Página anterior"
            size="icon"
          >
            <ChevronLeft />
          </Button>
          <Button
            variant="outline"
            className="h-8 w-8 p-0"
            onClick={() => table.nextPage()}
            disabled={!table.getCanNextPage()}
            title="Página siguiente"
            size="icon"
          >
            <ChevronRight />
          </Button>
          <Button
            variant="outline"
            className="hidden h-8 w-8 p-0 lg:flex"
            onClick={() => table.setPageIndex(table.getPageCount() - 1)}
            disabled={!table.getCanNextPage()}
            title="Última página"
            size="icon"
          >
            <ChevronsRight />
          </Button>
        </div>
      </div>
    </div>
  );
}
