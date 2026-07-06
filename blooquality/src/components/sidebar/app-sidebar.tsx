import { Sidebar, SidebarHeader } from "../ui/sidebar";
import Link from "next/link";
import { Button } from "../ui/button";

import { AppSidebarContent } from "./sidebar-content";
import { auth } from "@/auth";
import { AppSidebarFooter } from "./app-sidebar-footer";
import { Logo } from "./logo";

export async function AppSidebar() {
  const session = await auth()
  return (
    <>
      <Sidebar variant='inset' collapsible="offcanvas">
        <SidebarHeader className="inline-flex">
          <div className="flex gap-2 items-center justify-around w-fit mx-auto">
            <Button variant='link' className="h-fit">
              <Link href='/'>
                <Logo/>
              </Link>
            </Button>
          </div>
        </SidebarHeader>
        <AppSidebarContent/>
        <AppSidebarFooter user={session?.user}/>
      </Sidebar>
    </>
  )
}


