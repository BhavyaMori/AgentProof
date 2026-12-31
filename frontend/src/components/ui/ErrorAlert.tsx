import { AlertCircle, RefreshCw } from "lucide-react";
import { Button } from "./Button";
import { cn } from "@/utils/cn";

export interface ErrorAlertProps {
  title?: string;
  message: string;
  errorCode?: string;
  onRetry?: () => void;
  className?: string;
}

export function ErrorAlert({
  title = "Unable to load data",
  message,
  errorCode,
  onRetry,
  className,
}: ErrorAlertProps): JSX.Element {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col gap-3 rounded-card border border-status-danger/40 bg-status-danger/10 p-4 sm:flex-row sm:items-center sm:justify-between",
        className
      )}
    >
      <div className="flex items-start gap-3">
        <AlertCircle
          className="mt-0.5 h-4 w-4 shrink-0 text-status-danger"
          aria-hidden="true"
        />
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">{title}</p>
          <p className="text-xs text-muted">{message}</p>
          {errorCode && (
            <p className="font-mono text-[11px] text-status-danger">{errorCode}</p>
          )}
        </div>
      </div>
      {onRetry && (
        <Button
          variant="danger"
          size="sm"
          onClick={onRetry}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
        >
          Retry
        </Button>
      )}
    </div>
  );
}
