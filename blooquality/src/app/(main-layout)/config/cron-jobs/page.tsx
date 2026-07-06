import { CronJobTable } from "./components/cron-job-table";

export const metadata = {
  title: 'Automatización',
};
export default async function RuleTypePage() {
  return (
    <CronJobTable className='pb-10 px-12'/>
  );
}
