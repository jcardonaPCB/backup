import { getDashboards } from "@/lib/utils/dashboards"
import type { Metadata } from "next"
import { redirect } from "next/navigation"
import z from "zod"
import { TenantDashboard } from "./tenant-dashboard"
import { getConfig } from "@/lib/server/envConf"

type LookerType = 'profiling' | 'diagnosis' | 'remediation' | 'catalog' | 'glossary'

export const metadata: Metadata = {
  title: 'Reportes',
}
export default async function Dashboards({
  searchParams,
}: { searchParams: Promise<{ type?: LookerType }> }) {
  const { type } = await searchParams
  const dashboards = await getDashboards()
  const source = dashboards[type as LookerType] || 'profiling'
  // If the dashboard is not enabled/valid redirect to avoid a blank screen
  if (!source) {
    return redirect("/")
  }
  let dashboardNode: React.ReactElement
  // Check if it is an url to just embed it
  if (z.string().url().safeParse(source).success) {
    dashboardNode = <iframe
      className="border-0 rounded-2xl w-full max-w-7xl h-full max-h-svh"
      title="Reportes Bloo"
      src={`${source}`}
      sandbox="allow-storage-access-by-user-activation allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox"
      allowFullScreen
    />
  } else {
    dashboardNode = <TenantDashboard key={source} id={source} supersetDomain={getConfig().SUPERSET_DOMAIN} className="border-0 rounded-2xl w-full max-w-7xl h-full max-h-svh"/>
  }
  return (
    <div className="w-full h-full flex justify-center items-center pb-4 md:px-10">
      {dashboardNode}
    </div>
  );
}
