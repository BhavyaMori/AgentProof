import { NavLink } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import {
  Database,
  FileBarChart2,
  FlaskConical,
  Gauge,
  GitCompareArrows,
  LayoutDashboard,
  ShieldAlert,
  ShieldCheck,
  X,
  type LucideIcon,
} from "lucide-react";
import { getHealth } from "@/services/api";
import { NAV_ITEMS, type NavIconKey } from "@/theme/tokens";
import { cn } from "@/utils/cn";

const ICON_MAP: Record<NavIconKey, LucideIcon> = {
  dashboard: LayoutDashboard,
  testing: FlaskConical,
  benchmarks: Gauge,
  redTeam: ShieldAlert,
  comparison: GitCompareArrows,
  datasets: Database,
  reports: FileBarChart2,
};

export interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  mobileOpen,
  onCloseMobile,
}: SidebarProps): JSX.Element {
  const { isSuccess, isLoading } = useQuery({
    queryKey: ["api-health"],
    queryFn: getHealth,
    refetchInterval: 30_000,
    retry: 1,
  });

  const statusLabel = isLoading
    ? "Checking..."
    : isSuccess
      ? "Connected"
      : "Offline";

  const dotClass = isLoading
    ? "bg-status-warning animate-pulse"
    : isSuccess
      ? "bg-status-success"
      : "bg-status-danger";

  return (
    <>
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            key="sidebar-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="fixed inset-0 z-40 bg-canvas/75 backdrop-blur-sm lg:hidden"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
        )}
      </AnimatePresence>

      <aside
        aria-label="Primary Navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex h-dvh w-sidebar flex-col border-r border-border bg-surface/95 backdrop-blur-md transition-transform duration-200 ease-out lg:translate-x-0",
          mobileOpen ? "translate-x-0 shadow-2xl shadow-black/50" : "-translate-x-full"
        )}
      >
        {/* Brand mark */}
        <div className="flex h-header shrink-0 items-center justify-between border-b border-border px-4">
          <div className="flex items-center gap-2.5">
            <motion.div
              whileHover={{ scale: 1.05 }}
              transition={{ type: "spring", stiffness: 400, damping: 22 }}
              className="flex h-8 w-8 items-center justify-center rounded-control border border-accent/40 bg-accent/15 text-accent shadow-accent-glow"
            >
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </motion.div>
            <div className="leading-tight">
              <p className="text-[15px] font-bold tracking-tight text-foreground">
                AgentProof
              </p>
              <p className="font-mono text-[9px] font-medium tracking-[0.18em] text-muted">
                EVALUATION CONSOLE
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-control p-1.5 text-muted transition-colors hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Exact 7 navigation sections */}
        <nav className="flex-1 overflow-y-auto px-3 py-4">
          <p className="mb-2 px-3 font-mono text-[10px] font-medium uppercase tracking-[0.14em] text-muted/70">
            Workspace
          </p>
          <ul className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = ICON_MAP[item.icon];
              return (
                <li key={item.path}>
                  <NavLink
                    to={item.path}
                    end={item.path === "/"}
                    onClick={onCloseMobile}
                    className={({ isActive }) =>
                      cn(
                        "group relative flex items-center gap-3 rounded-control px-3 py-2.5 text-[13px] font-medium transition-colors duration-150",
                        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
                        isActive
                          ? "text-foreground"
                          : "text-muted hover:bg-elevated/70 hover:text-foreground"
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <motion.span
                            layoutId="sidebar-active-nav"
                            transition={{
                              type: "spring",
                              stiffness: 420,
                              damping: 32,
                            }}
                            className="absolute inset-0 -z-10 rounded-control border border-accent/40 bg-accent/15 shadow-card"
                            aria-hidden="true"
                          />
                        )}
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-105",
                            isActive
                              ? "text-accent"
                              : "text-muted group-hover:text-foreground"
                          )}
                          aria-hidden="true"
                        />
                        <span className="truncate tracking-[-0.01em]">
                          {item.label}
                        </span>
                      </>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>

        {/* Footer API health status strip */}
        <div className="shrink-0 border-t border-border bg-canvas/40 px-4 py-3">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="font-medium text-muted">API Status</span>
            <span className="inline-flex items-center gap-1.5 rounded-pill border border-border bg-elevated/70 px-2 py-0.5 font-mono text-[10px] font-medium text-foreground">
              <span className="relative flex h-2 w-2" aria-hidden="true">
                {isSuccess && (
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-status-success opacity-60" />
                )}
                <span
                  className={cn("relative inline-flex h-2 w-2 rounded-full", dotClass)}
                />
              </span>
              {statusLabel}
            </span>
          </div>
        </div>
      </aside>
    </>
  );
}
