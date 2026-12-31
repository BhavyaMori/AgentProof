import { cn } from "@/utils/cn";

export interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className }: SkeletonProps): JSX.Element {
  return (
    <div
      className={cn("ap-skeleton-shimmer rounded-control", className)}
      aria-hidden="true"
    />
  );
}

export function SkeletonCard({ className }: SkeletonProps): JSX.Element {
  return (
    <div
      className={cn(
        "rounded-card border border-border bg-surface p-5 shadow-card space-y-3",
        className
      )}
      aria-busy="true"
      aria-label="Loading metric"
    >
      <div className="flex items-center justify-between">
        <Skeleton className="h-3 w-1/3" />
        <Skeleton className="h-7 w-7 rounded-control" />
      </div>
      <Skeleton className="h-8 w-1/2" />
      <Skeleton className="h-3 w-2/3" />
    </div>
  );
}

export interface SkeletonTableProps {
  rows?: number;
  columns?: number;
}

export function SkeletonTable({
  rows = 5,
  columns = 4,
}: SkeletonTableProps): JSX.Element {
  return (
    <div
      className="rounded-card border border-border bg-surface shadow-card overflow-hidden"
      aria-busy="true"
      aria-label="Loading table data"
    >
      <div className="border-b border-border bg-elevated/60 px-4 py-3 flex gap-4">
        {Array.from({ length: columns }).map((_, idx) => (
          <Skeleton key={`head-${idx}`} className="h-3 flex-1" />
        ))}
      </div>
      <div className="divide-y divide-border/70">
        {Array.from({ length: rows }).map((_, rowIdx) => (
          <div key={`row-${rowIdx}`} className="px-4 py-3.5 flex gap-4">
            {Array.from({ length: columns }).map((_, colIdx) => (
              <Skeleton key={`cell-${rowIdx}-${colIdx}`} className="h-4 flex-1" />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
