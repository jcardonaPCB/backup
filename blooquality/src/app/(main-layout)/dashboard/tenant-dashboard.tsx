'use client'

import { embedDashboard } from "@superset-ui/embedded-sdk";
import { useEffect } from "react";
import "./dashboard.css"
import { fetchSupersetToken } from "./superset";

type TenantDashboardProps = {
  id: string,
  supersetDomain: string,
}

export function TenantDashboard({ id, supersetDomain, className }: TenantDashboardProps & React.ComponentPropsWithoutRef<'div'>) {
  useEffect(() => {
    embedDashboard({
      id,
      supersetDomain,
      mountPoint: document.getElementById("superset") as HTMLElement,
      iframeTitle: "Reportes Bloo",
      fetchGuestToken: () => fetchSupersetToken(id),
      dashboardUiConfig: {
        hideTitle: true,
        filters: {
          expanded: true,
        }
      },
      iframeSandboxExtras: ['allow-top-navigation', 'allow-popups-to-escape-sandbox'],
      referrerPolicy: "same-origin"
    });
  }, [id, supersetDomain])

  return (
    <div id="superset" className={className}/>
  )
}