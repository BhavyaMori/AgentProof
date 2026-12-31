import { useState, type ReactNode } from "react";
import { Sidebar } from "./Sidebar";
import { TopHeader } from "./TopHeader";
import type { BadgeVariant } from "@/components/ui";

export interface AppShellProps {
  title: string;
  breadcrumb?: string;
  statusBadge?: {
    label: string;
    variant?: BadgeVariant;
  };
  headerActions?: ReactNode;
  children: ReactNode;
}

export function AppShell({
  title,
  breadcrumb,
  statusBadge,
  headerActions,
  children,
}: AppShellProps): JSX.Element {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-canvas text-foreground">
      <Sidebar
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader
          title={title}
          breadcrumb={breadcrumb}
          statusBadge={statusBadge}
          actions={headerActions}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />

        <main className="flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-content p-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
