import type { Column } from '@tanstack/react-table';

/**
 * Meta field on tnastack table can be anything, ts complaings, so extend it 
 */
declare module '@tanstack/react-table' {
  interface ColumnMeta<TData, TValue> {
    filterComponent?: (column: Column<TData, TValue>) => React.ReactNode;
  }
}