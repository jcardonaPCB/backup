'use client'
import Link from "next/link";
import { SidebarGroup, SidebarGroupLabel, SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "../ui/sidebar";
import { usePathname, useSearchParams } from "next/navigation";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "../ui/collapsible";
import { ChevronDown } from "lucide-react";
import { useState } from "react";

/**
 * Nextjs doesnt provide and support an easy way to access current path in server components,
 * so its necessary to access them in the client, if a way to do it is found, this could and should
 * be a server component, on every route change the sidebar is going to be rerendered
 * shouldnt be an important issue, but if its mandatory to optimize it should revert this changes to a previous commit
 * and found a different way to handle "getting the path"
 */

export function AppSideBarMenuGroup({
  label,
  children,
  defaultOpen = false,
  root
}: { label: string; children: React.ReactNode; defaultOpen?: boolean; root: string }) {
  const path = usePathname()
  const [open, setOpen] = useState(defaultOpen)
  return (
    <Collapsible open={open} onOpenChange={s => setOpen(s)} className="group/collapsible">
      <SidebarGroup>
        <SidebarGroupLabel
          asChild
          className={`hover:bg-secondary cursor-pointer ${path.split('/')[1] === root ? 'bg-secondary': ''} `}
        >
          <CollapsibleTrigger className="break-words whitespace-normal overflow-visible">
            {label}
            <ChevronDown className="ml-auto transition-transform group-data-[state=open]/collapsible:rotate-180" />
          </CollapsibleTrigger>
        </SidebarGroupLabel>
        <CollapsibleContent className="pt-1">
          <SidebarMenu>{children}</SidebarMenu>
        </CollapsibleContent>
      </SidebarGroup>
    </Collapsible>
  );
}

export function AppSidebarMenuItem({
  icon,
  label,
  href,
}: { icon: React.ReactElement; label: string; href: string }) {
  const path = usePathname();
  const searchParams = useSearchParams();
  const queryString = searchParams.toString();
  const fullPath = queryString ? `${path}?${queryString}` : path;
  return (
    <SidebarMenuItem>
      <SidebarMenuButton asChild className={`h-12 ${fullPath === href ? 'bg-accent' : ''}`}>
        <Link href={href} className="flex gap-1 items-center">
          {icon}
          <span>{label}</span>
        </Link>
      </SidebarMenuButton>
    </SidebarMenuItem>
  );
}