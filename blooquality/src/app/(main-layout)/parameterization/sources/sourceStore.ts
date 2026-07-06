import type { Subsidiary } from "@/lib/schema/parametization/subsidiary";
import { create } from "zustand";
import { combine } from 'zustand/middleware';

export const useSourceStore = create(
  combine(
    {
      isDialogOpen: false,
      company: undefined as Subsidiary | undefined ,
      isDeleting: false
    },
    (set) => ({
      setIsDialogOpen: (by: boolean, data: Subsidiary | undefined = undefined) => set({isDialogOpen: by, company: data}),
      setIsDeleting: (by: boolean, data: Subsidiary | undefined = undefined) => set({isDeleting: by, company: data}),
      reset: ()=> set({isDeleting: false, isDialogOpen: false, company: undefined})
    })
  )
)