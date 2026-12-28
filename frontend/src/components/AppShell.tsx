'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Sidebar } from './Sidebar';

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  // Full-bleed immersive experience on "/" (3D World) and "/chat" (modern AI workspace)
  const isImmersiveRoute = pathname === '/' || pathname === '/chat';

  if (isImmersiveRoute) {
    return <>{children}</>;
  }

  return (
    <div className="min-h-screen flex bg-[#F5F8FC] text-[#243247]">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-3">
          <div className="text-xs text-slate-500 font-medium truncate min-w-0">
            LEGAL AI ASSISTANT — Hệ thống tra cứu pháp luật thông minh
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <Link
              href="/chat"
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#EFF6FF] text-[#0F2544] border border-blue-200 hover:bg-blue-100 transition whitespace-nowrap shrink-0"
            >
              AI Chat Workspace
            </Link>
            <Link
              href="/"
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#0F2544] text-white hover:bg-[#1E3A5F] transition whitespace-nowrap shrink-0"
            >
              Mở Legal AI World 3D
            </Link>
          </div>
        </header>
        <main className="flex-1 p-6 max-w-7xl mx-auto w-full">{children}</main>
      </div>
    </div>
  );
}
