import { auth } from "@/auth";
import { container } from "@/lib/services/container";
import type { EtcdService } from "../services/etcd-service";
import { diId } from "../services/di-types";
import type { DashboardConfig } from "../types";

export async function getDashboards(): Promise<DashboardConfig> {
  const org = (await auth())?.user?.orgName || ''
  const etcd3: EtcdService = container.get(diId.etcdService)
  return await etcd3.getKeyJson(`/blooquality/dashboards/${org}`) as DashboardConfig
}