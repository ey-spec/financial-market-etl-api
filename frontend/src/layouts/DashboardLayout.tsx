import { useState } from "react";
import { Outlet } from "react-router-dom";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";

export function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="flex min-h-screen text-foreground">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onMenuOpen={() => setSidebarOpen(true)} />
        <main className="flex-1 px-4 py-4 sm:px-5 sm:py-5">
          <div className="mx-auto max-w-[1440px] space-y-4">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
