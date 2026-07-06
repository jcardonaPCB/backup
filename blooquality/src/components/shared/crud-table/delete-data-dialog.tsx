import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { AlertDialogDescription } from '@radix-ui/react-alert-dialog';
import { forwardRef, type Ref, useImperativeHandle, useState } from 'react';
import type { ApiException } from '@/lib/schema/api-types';

export type DeleteDialogHandle<T> = {
  open: (d: T)=> void
}

type DeleteDataDialogProps<T> = {
  dataKey: string
  deleteFn: (id: any) => void 
  message: (d: T) => string
}

function deleteDataDialog<T extends { id: number }>(props: DeleteDataDialogProps<T>, ref: Ref<DeleteDialogHandle<T>>) {
  const queryClient = useQueryClient();
  const deleteDataMutation = useMutation({
    mutationFn: async (id: number) => props.deleteFn(id), //If isDeleting is true company should be valid
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [props.dataKey] });
      toast.warning(`Se ha elimado correctamente`);
      setOpen(false)
    },
    onError: async (_e: ApiException) => {
      toast.error(`No es posible eliminar la entidad`);
    },
  });
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<T>();

  useImperativeHandle(ref, ()=>({
    open: (d: T)=> {
      setOpen(true)
      setData(d)
    }
  }),[])
  if(!data)
    return null
  
  const onDelete = () => {
    deleteDataMutation.mutate(data.id);
  };
  return (
    <AlertDialog open={open} onOpenChange={setOpen}>
      <AlertDialogContent className="overflow-y-auto max-h-[90vh] max-w-[90vw]">
        <AlertDialogHeader>
          <AlertDialogTitle>¿Estás seguro?</AlertDialogTitle>
        </AlertDialogHeader>
        <AlertDialogDescription>
          {props.message(data)}
        </AlertDialogDescription>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancelar</AlertDialogCancel>
          <AlertDialogAction
            onClick={onDelete}
            disabled={deleteDataMutation.isPending}
          >
            Aceptar
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

export const DeleteDataDialog = forwardRef(deleteDataDialog) as <T>(
  props: DeleteDataDialogProps<T> & { ref: Ref<DeleteDialogHandle<T>> },
) => React.ReactElement;
