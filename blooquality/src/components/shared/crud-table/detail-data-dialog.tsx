import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';

import {
  forwardRef,
  type ReactElement,
  type Ref,
  useImperativeHandle,
  useState,
} from 'react';

export type DetailComponent<T> = (data: T) => React.ReactNode;

export type DetailDialogHandle<T> = {
  open: (d: T) => void;
};

type DetailDialogProps<T> = {
  detailComponent: DetailComponent<T>;
  title: string;
};

function detailDataDialog<T>(
  { detailComponent, title }: DetailDialogProps<T>,
  ref: Ref<DetailDialogHandle<T>>,
) {
  const [open, setIsOpen] = useState(false);
  const [data, setData] = useState<T>();

  useImperativeHandle(
    ref,
    () => ({
      open: (data: T) => {
        setData(data);
        setIsOpen(true);
      },
    }),
    [],
  );

  if (!data) return null;

  return (
    <Dialog open={open} onOpenChange={setIsOpen}>
      <DialogContent
        aria-describedby={undefined}
        className="overflow-y-auto max-h-[90vh] md:max-w-2xl md:px-16"
      >
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
        </DialogHeader>
        {detailComponent(data)}
      </DialogContent>
    </Dialog>
  );
}

export const DetailDataDialog = forwardRef(detailDataDialog) as <T>(
  props: DetailDialogProps<T> & { ref: Ref<DetailDialogHandle<T>> },
) => ReactElement;
