import type { ReactNode } from "react";
import { ChevronRight, Menu, Search } from "lucide-react";
import { Badge, ServerActivityBar, type BadgeVariant } from "@/components/ui";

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
    <header className="relative z-30 flex h-header shrink-0 items-center justify-between gap-4 border-b border-border bg-surface/85 px-4 backdrop-blur-md sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-control border border-transparent p-1.5 text-muted transition-colors hover:border-border hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="flex min-w-0 items-center gap-2">
          {breadcrumb && (
            <div className="hidden items-center gap-1.5 text-xs text-muted sm:flex">
              <span className="font-medium text-muted/80">AgentProof</span>
              <ChevronRight className="h-3.5 w-3.5 text-border" aria-hidden="true" />
              <span className="font-medium">{breadcrumb}</span>
              <ChevronRight className="h-3.5 w-3.5 text-border" aria-hidden="true" />
            </div>
          )}
          <h1 className="truncate text-[15px] font-semibold tracking-tight text-foreground sm:text-base">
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

      <div className="flex shrink-0 items-center gap-2.5 sm:gap-3">
        <div
          className="hidden items-center gap-2 rounded-control border border-border bg-canvas/80 px-2.5 py-1.5 text-xs text-muted md:flex"
          aria-hidden="true"
        >
          <Search className="h-3.5 w-3.5" />
          <span>Quick jump</span>
          <kbd className="rounded border border-border bg-elevated px-1.5 py-0.5 font-mono text-[10px] font-medium text-foreground">
            Ctrl K
          </kbd>
        </div>
        {actions}
      </div>

      {/* Animated progress bar shown while any server request is in flight */}
      <ServerActivityBar />
    </header>
  );
}
