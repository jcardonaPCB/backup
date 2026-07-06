import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '../../ui/dialog';
import { forwardRef, type Ref, useImperativeHandle, useState } from 'react';
import type { AddComponentType } from './crud-table';

export type AddDialogHandle<T> = {
  open: (d?: T) => void;
};

type AddDataDialogProps<T> = {
  title?: string;
  editTitle?: (s: T) => string
  addComponent?: AddComponentType<T>;
};

function addDataDialog<T>(
  props: AddDataDialogProps<T>,
  ref: Ref<AddDialogHandle<T>>,
) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<T>();
  const onDataSuccess = () => {
    setOpen(false);
  };
  const onDataError = (e: any) => {
    //setIsAddDialogOpen(false)
    console.error(e);
  };

  useImperativeHandle(ref, () => ({
    open: (data?: T) => {
      setData(data);
      setOpen(true);
    },
  }),[]);

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent
        aria-describedby={undefined}
        className="overflow-y-auto max-h-[90vh] max-w-[90vw] "
      >
        <DialogHeader>
          <DialogTitle>{data ? props.editTitle?.(data): props.title ?? 'Acción'}</DialogTitle>
        </DialogHeader>
        {props.addComponent?.({ onDataError, onDataSuccess, data })}
      </DialogContent>
    </Dialog>
  );
}

export const AddDataDialog = forwardRef(addDataDialog) as <T>(
  props: AddDataDialogProps<T> & { ref: Ref<AddDialogHandle<T>> },
) => React.ReactElement;
