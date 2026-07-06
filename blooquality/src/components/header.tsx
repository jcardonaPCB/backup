'use client'
import { SidebarToggle } from "./sidebar/sidebar-toggle";
export function AppHeader() {
  return (
    <header className="flex items-center px-2 py-1 gap-2 h-16 sticky top-0 rounded-full">
      <SidebarToggle />
    </header>
  )
}
