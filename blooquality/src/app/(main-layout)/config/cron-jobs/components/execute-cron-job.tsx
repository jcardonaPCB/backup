import type { CronJob } from '@/lib/schema/config/cron-job';
import { Button } from '@/components/ui/button';
import { useMutation } from '@tanstack/react-query';
import type { HTTPError } from 'ky';
import { LucideFileTerminal } from 'lucide-react';
import { toast } from 'sonner';
import { executeCronJob } from '../actions/cron-job-actions';
import { unwrapApiResponsePromise } from '@/lib/api';

export function ExecuteCronJob({ cronJob }: { cronJob: CronJob }) {
  const mutatation = useMutation<{message: string}, HTTPError>({
    mutationKey: ['patch', 'cron-job'],
    mutationFn: async () => unwrapApiResponsePromise(executeCronJob(cronJob.id)),
    onError: (e) => {
      toast.error(`Error ejecutando el job ${e.message}`);
    },
    onSuccess: (m)=> {
      toast.info(`Correcto: ${m.message}`)
    }
  });
  return (
    <Button
      className='cursor-pointer'
      variant={'secondary'}
      size={'icon'}
      title="Avanzar fase"
      onClick={(e) => {
        e.stopPropagation();
        mutatation.mutate();
      }}
      disabled={mutatation.isPending}
    >
      <LucideFileTerminal />
    </Button>
  );
}
