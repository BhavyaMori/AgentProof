import type { ReactNode } from "react";
import { Badge, type BadgeVariant } from "./Badge";
import { cn } from "@/utils/cn";

export interface MetricTileProps {
  label: string;
  value: string | number;
  sublabel?: string;
  delta?: string;
  badgeVariant?: BadgeVariant;
  icon?: ReactNode;
  className?: string;
}

export function MetricTile({
  label,
  value,
  sublabel,
  delta,
  badgeVariant = "neutral",
  icon,
  className,
}: MetricTileProps): JSX.Element {
  return (
    <div
      className={cn(
        "group relative rounded-card border border-border bg-surface p-5 shadow-card flex flex-col gap-2.5 transition-all duration-200 hover:border-accent/40 hover:bg-elevated/40",
        className
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">
          {label}
        </span>
        {icon && (
          <span
            className="flex h-7 w-7 items-center justify-center rounded-control border border-border bg-elevated/70 text-muted transition-colors duration-200 group-hover:border-accent/30 group-hover:text-accent"
            aria-hidden="true"
          >
            {icon}
          </span>
        )}
      </div>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-mono text-2xl font-semibold tracking-tight text-foreground tabular-nums">
          {value}
        </span>
        {delta && <Badge variant={badgeVariant}>{delta}</Badge>}
      </div>
      {sublabel && (
        <span className="text-xs leading-snug text-muted">{sublabel}</span>
      )}
    </div>
  );
}
