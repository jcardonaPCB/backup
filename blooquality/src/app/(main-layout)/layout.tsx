import { AppHeader } from '@/components/header';
import { AppSidebar } from '@/components/sidebar/app-sidebar';
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar';
import { cookies } from 'next/headers';

export default async function GeneralLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const cookieStore = await cookies();
  const sidebarCookie = cookieStore.get('sidebar:state');
  const isCollapsed = sidebarCookie?.value !== 'false';
  return (
    <SidebarProvider defaultOpen={isCollapsed}>
      <AppSidebar />
      <SidebarInset className="overflow-hidden">
        <AppHeader />
        {children}
      </SidebarInset>
    </SidebarProvider>
  );
}
