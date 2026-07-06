'use client'

import { SidebarFooter, SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "../ui/sidebar"
import { DropdownMenu, DropdownMenuItem, DropdownMenuTrigger } from "@radix-ui/react-dropdown-menu"
import Image from 'next/image'
import { useTheme } from "next-themes"
import { LogOut, Moon, Sun } from "lucide-react"
import {signOut} from "next-auth/react"
import type { User } from "next-auth"
import { DropdownMenuContent } from "../ui/dropdown-menu"

export function AppSidebarFooter({ user }: { user: User | undefined }) {
  if (user === undefined) {
    return (<></>)
  }
  return (
    <SidebarFooter>
      <div className="flex items-center gap-1 justify-around">
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <SidebarMenuButton>
                  <Image src={`/images/icon.png`} alt={''} width="24" height="24" className="rounded-full dark:invert-0 invert duration-200 transform transition-all"/>
                  <span className="truncate">{user.email}</span>
                </SidebarMenuButton>

              </DropdownMenuTrigger>
              <DropdownMenuContent side="top" className="w-(--radix-popper-anchor-width)">
                <ThemeButton />
                <SignOut />
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </div>
    </SidebarFooter>
  )
}

function ThemeButton() {
  const { setTheme, theme } = useTheme()
  const sTheme = () => {
    if (theme === 'dark') {
      setTheme('light')
    } else {
      setTheme('dark')
    }
  }
  return (
    <DropdownMenuItem className="cursor-pointer" onSelect={() => sTheme()}>
      <div className="flex justify-between py-1 px-5">
        {theme === 'dark' ? <><span className="text-left flex-1">Modo claro</span><Sun /></> :
          <><span className="text-left">Modo oscuro</span> <Moon /></>}
      </div>

    </DropdownMenuItem>
  )
}

function SignOut() {
  return (
    <DropdownMenuItem className="cursor-pointer" onSelect={()=> signOut({redirect: true})}>
      <div className="flex justify-between py-1 px-5">
        <span className="text-left flex-1">Cerrar sesión</span>
        <LogOut />
      </div>
    </DropdownMenuItem>
  )
}