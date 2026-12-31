import type { ReactNode } from "react";
import { Menu, Search } from "lucide-react";
import { Badge, type BadgeVariant } from "@/components/ui";

export interface TopHeaderProps {
  title: string;
  breadcrumb?: string;
  statusBadge?: {
    label: string;
    variant?: BadgeVariant;
  };
  actions?: ReactNode;
  onOpenMobileMenu: () => void;
}

export function TopHeader({
  title,
  breadcrumb,
  statusBadge,
  actions,
  onOpenMobileMenu,
}: TopHeaderProps): JSX.Element {
  return (
    <header className="sticky top-0 z-30 flex h-header items-center justify-between gap-4 border-b border-border bg-surface/95 px-4 backdrop-blur-sm sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-control p-1.5 text-muted hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="flex min-w-0 items-center gap-2">
          {breadcrumb && (
            <>
              <span className="hidden text-xs text-muted sm:inline">
                AgentProof
              </span>
              <span className="hidden text-xs text-border sm:inline">/</span>
              <span className="hidden text-xs text-muted sm:inline">
                {breadcrumb}
              </span>
              <span className="hidden text-xs text-border sm:inline">/</span>
            </>
          )}
          <h1 className="truncate text-sm font-semibold tracking-tight text-foreground sm:text-base">
            {title}
          </h1>
          {statusBadge && (
            <Badge
              variant={statusBadge.variant ?? "accent"}
              dot
              className="hidden sm:inline-flex"
            >
              {statusBadge.label}
            </Badge>
          )}
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div
          className="hidden items-center gap-2 rounded-control border border-border bg-canvas px-2.5 py-1 text-xs text-muted md:flex"
          aria-hidden="true"
        >
          <Search className="h-3.5 w-3.5" />
          <span>Quick jump</span>
          <kbd className="rounded border border-border bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-foreground">
            Ctrl K
          </kbd>
        </div>
        {actions}
      </div>
    </header>
  );
}
