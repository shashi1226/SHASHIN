import * as React from "react";

export interface LoadingStateProps {
  label?: string;
  size?: "compact" | "regular";
  className?: string;
}

export type FeedbackVariant = "success" | "warning" | "error" | "info";

export interface FeedbackMessageProps {
  variant: FeedbackVariant;
  title?: string;
  description?: string;
  className?: string;
}

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}

const feedbackStyles: Record<FeedbackVariant, string> = {
  success: "border-success/30 bg-success/10 text-success",
  warning: "border-warning/30 bg-warning/10 text-warning",
  error: "border-danger/30 bg-danger/10 text-danger",
  info: "border-border bg-surface-secondary text-foreground",
};

/** A theme-aware loading indicator with one polite screen-reader announcement. */
export function LoadingState({
  label = "Loading...",
  size = "regular",
  className = "",
}: LoadingStateProps) {
  const isCompact = size === "compact";

  return (
    <div
      role="status"
      className={`inline-flex items-center gap-2.5 text-muted-foreground ${
        isCompact ? "text-xs" : "text-sm"
      } ${className}`.trim()}
    >
      <span
        aria-hidden="true"
        className={`shrink-0 animate-spin rounded-full border-2 border-current border-r-transparent motion-reduce:animate-none ${
          isCompact ? "size-3.5" : "size-5"
        }`}
      />
      <span>{label}</span>
    </div>
  );
}

/** A semantic feedback message; role supplies the live-region behavior. */
export function FeedbackMessage({
  variant,
  title,
  description,
  className = "",
}: FeedbackMessageProps) {
  const isUrgent = variant === "error";
  const role = isUrgent ? "alert" : "status";

  return (
    <div
      role={role}
      className={`rounded-control border px-4 py-3 ${feedbackStyles[variant]} ${className}`.trim()}
    >
      {title ? <p className="text-sm font-semibold">{title}</p> : null}
      {description ? (
        <p className={`${title ? "mt-1" : ""} text-sm leading-6 opacity-90`}>
          {description}
        </p>
      ) : null}
    </div>
  );
}

/** A reusable, responsive presentation for a section with no content yet. */
export function EmptyState({
  title,
  description,
  icon,
  action,
  className = "",
}: EmptyStateProps) {
  const titleId = React.useId();

  return (
    <section
      aria-labelledby={titleId}
      className={`flex w-full flex-col items-center justify-center rounded-panel border border-dashed border-border bg-surface px-5 py-10 text-center sm:px-8 sm:py-14 ${className}`.trim()}
    >
      {icon ? (
        <div
          aria-hidden="true"
          className="mb-4 flex size-12 items-center justify-center text-muted-foreground [&>svg]:size-8"
        >
          {icon}
        </div>
      ) : null}
      <h2 id={titleId} className="text-lg font-semibold text-foreground">
        {title}
      </h2>
      <p className="mt-2 max-w-md text-sm leading-6 text-muted-foreground">
        {description}
      </p>
      {action ? <div className="mt-6">{action}</div> : null}
    </section>
  );
}
