import { create } from 'zustand';

export type DataTableStore<T> = {
  selection: T[];
  setSelection: (t: T[]) => void;
};

export const createDataTableStore = <T>() =>
  create<DataTableStore<T>>((set) => ({
    selection: [],
    setSelection: (items: T[]) => { set({ selection: items })},
}));
