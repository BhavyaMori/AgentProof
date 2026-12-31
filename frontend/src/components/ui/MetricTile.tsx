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
        "rounded-card border border-border bg-surface p-4 flex flex-col gap-2",
        className
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-muted">{label}</span>
        {icon && <span className="text-muted" aria-hidden="true">{icon}</span>}
      </div>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-mono text-2xl font-semibold tracking-tight text-foreground tabular-nums">
          {value}
        </span>
        {delta && <Badge variant={badgeVariant}>{delta}</Badge>}
      </div>
      {sublabel && <span className="text-xs text-muted">{sublabel}</span>}
    </div>
  );
}
