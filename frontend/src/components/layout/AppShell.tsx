import { useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { motion } from "motion/react";
import { Sidebar } from "./Sidebar";
import { TopHeader } from "./TopHeader";
import { ServerLoadingPill, type BadgeVariant } from "@/components/ui";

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
  const location = useLocation();

  return (
    <div className="fixed inset-0 flex h-dvh w-full overflow-hidden bg-canvas text-foreground">
      {/* Fixed Left Sidebar (always pinned on desktop, slide-over drawer on mobile) */}
      <Sidebar
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      {/* Right Column: Fixed Top Header + Independently Scrollable Content */}
      <div className="flex h-full min-w-0 flex-1 flex-col overflow-hidden lg:pl-sidebar">
        <TopHeader
          title={title}
          breadcrumb={breadcrumb}
          statusBadge={statusBadge}
          actions={headerActions}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />

        <main
          className="flex-1 overflow-y-auto overflow-x-hidden scroll-smooth"
          tabIndex={-1}
        >
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto w-full max-w-content p-4 sm:p-6"
          >
            {children}
          </motion.div>
        </main>
      </div>

      {/* Automatic server request loader pill */}
      <ServerLoadingPill />
    </div>
  );
}
