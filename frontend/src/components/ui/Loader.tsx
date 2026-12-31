import { useIsFetching, useIsMutating } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Loader2 } from "lucide-react";
import { cn } from "@/utils/cn";

export type SpinnerSize = "sm" | "md" | "lg";

const SPINNER_SIZES: Record<SpinnerSize, string> = {
  sm: "h-3.5 w-3.5",
  md: "h-5 w-5",
  lg: "h-8 w-8",
};

export interface SpinnerProps {
  size?: SpinnerSize;
  className?: string;
  label?: string;
}

export function Spinner({
  size = "md",
  className,
  label = "Loading",
}: SpinnerProps): JSX.Element {
  return (
    <span
      role="status"
      aria-live="polite"
      className={cn("inline-flex items-center justify-center", className)}
    >
      <Loader2
        className={cn("animate-spin text-accent", SPINNER_SIZES[size])}
        aria-hidden="true"
      />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export interface PageLoaderProps {
  title?: string;
  description?: string;
  className?: string;
}

export function PageLoader({
  title = "Loading workspace",
  description = "Fetching the latest data from the server…",
  className,
}: PageLoaderProps): JSX.Element {
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: "easeOut" }}
      role="status"
      aria-live="polite"
      className={cn(
        "flex flex-col items-center justify-center rounded-card border border-border bg-surface/80 px-6 py-14 text-center shadow-card",
        className
      )}
    >
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-accent/30 bg-accent/10 shadow-accent-glow">
        <Loader2
          className="h-5 w-5 animate-spin text-accent"
          aria-hidden="true"
        />
      </div>
      <p className="text-sm font-semibold tracking-tight text-foreground">
        {title}
      </p>
      <p className="mt-1 text-xs text-muted">{description}</p>
    </motion.div>
  );
}

/**
 * Slim indeterminate progress bar pinned below the sticky header.
 * Automatically activates whenever any TanStack Query request or mutation is running.
 */
export function ServerActivityBar(): JSX.Element {
  const fetchingCount = useIsFetching({
    predicate: (query) => query.queryKey[0] !== "api-health",
  });
  const mutatingCount = useIsMutating();
  const isBusy = fetchingCount > 0 || mutatingCount > 0;

  return (
    <div
      className="pointer-events-none absolute inset-x-0 bottom-0 h-[2px] overflow-hidden"
      aria-hidden={!isBusy}
    >
      <AnimatePresence>
        {isBusy && (
          <motion.div
            key="server-progress-bar"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="h-full w-full bg-accent/20"
          >
            <div className="ap-progress-bar h-full w-full bg-gradient-to-r from-accent via-status-cyan to-accent" />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/**
 * Subtle floating indicator shown whenever data is being fetched or sent to the server.
 */
export function ServerLoadingPill(): JSX.Element {
  const fetchingCount = useIsFetching({
    predicate: (query) => query.queryKey[0] !== "api-health",
  });
  const mutatingCount = useIsMutating();
  const isMutating = mutatingCount > 0;
  const isBusy = fetchingCount > 0 || isMutating;

  const message = isMutating
    ? "Waiting for server response…"
    : "Loading data…";

  return (
    <AnimatePresence>
      {isBusy && (
        <motion.div
          key="server-loading-pill"
          role="status"
          aria-live="polite"
          initial={{ opacity: 0, y: 12, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 10, scale: 0.96 }}
          transition={{ duration: 0.18, ease: "easeOut" }}
          className="pointer-events-none fixed bottom-5 right-5 z-40 inline-flex items-center gap-2.5 rounded-pill border border-accent/35 bg-surface/95 px-4 py-2 text-xs font-medium text-foreground shadow-accent-glow backdrop-blur-md"
        >
          <Loader2
            className="h-3.5 w-3.5 animate-spin text-accent"
            aria-hidden="true"
          />
          <span>{message}</span>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
