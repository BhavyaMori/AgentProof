import { NavLink } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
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
    ? "bg-status-warning"
    : isSuccess
      ? "bg-status-success"
      : "bg-status-danger";

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-canvas/75 backdrop-blur-sm lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Primary Navigation"
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-sidebar flex-col border-r border-border bg-surface transition-transform duration-200 lg:static lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand mark */}
        <div className="flex h-header items-center justify-between border-b border-border px-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-control border border-accent/40 bg-accent/15 text-accent">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="leading-tight">
              <p className="text-sm font-semibold tracking-tight text-foreground">
                AgentProof
              </p>
              <p className="font-mono text-[10px] tracking-widest text-muted">
                EVALUATION CONSOLE
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-control p-1 text-muted hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Exact 7 navigation sections */}
        <nav className="flex-1 overflow-y-auto px-3 py-4">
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
                        "flex items-center gap-3 rounded-control border px-3 py-2 text-sm font-medium transition-colors",
                        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
                        isActive
                          ? "border-accent/40 bg-accent/15 text-foreground"
                          : "border-transparent text-muted hover:bg-elevated hover:text-foreground"
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0",
                            isActive ? "text-accent" : "text-muted"
                          )}
                          aria-hidden="true"
                        />
                        <span className="truncate">{item.label}</span>
                      </>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>

        {/* Footer API health status strip */}
        <div className="border-t border-border px-4 py-3">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="text-muted">API Status</span>
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-foreground">
              <span
                className={cn("h-2 w-2 rounded-full", dotClass)}
                aria-hidden="true"
              />
              {statusLabel}
            </span>
          </div>
        </div>
      </aside>
    </>
  );
}
