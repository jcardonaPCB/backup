import type { FixPlan } from '@/lib/schema/plans/fix-plans';
import { Button } from '@/components/ui/button';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { LucideCalendarCheck, LucideStepForward } from 'lucide-react';
import { toast } from 'sonner';
import { advancePlan } from '../actions/plan-actions';
import { unwrapApiResponsePromise } from '@/lib/api';

export function AdvanceFixPlan({ fixplan }: { fixplan: FixPlan }) {
  const queryClient = useQueryClient()
  const mutatation = useMutation<FixPlan, Error>({
    mutationKey: ['patch', 'fix-plan'],
    mutationFn: async () => unwrapApiResponsePromise(advancePlan(fixplan.id)),
    onError: (e) => {
      toast.error(`Error avanzando el plan de mejora ${e.message}`);
    },
    onSuccess: ()=> {
      queryClient.invalidateQueries({exact: false, queryKey: ['fix-plan']})
    }
  });

  if (fixplan.status === 'CLOSING') {
    return <LucideCalendarCheck />;
  }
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
      <LucideStepForward />
    </Button>
  );
}
