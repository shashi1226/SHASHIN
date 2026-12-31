import * as React from "react";

type StatusTone = "neutral" | "success" | "warning" | "danger" | "accent";

export interface StatusBadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: StatusTone;
}

const tones: Record<StatusTone, string> = {
  neutral: "bg-surface-secondary text-muted-foreground",
  success: "bg-success/10 text-success",
  warning: "bg-warning/10 text-warning",
  danger: "bg-danger/10 text-danger",
  accent: "bg-accent/30 text-foreground",
};

export function StatusBadge({
  tone = "neutral",
  className = "",
  ...props
}: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex min-h-6 items-center rounded-full px-2.5 py-1 text-xs font-medium ${tones[tone]} ${className}`.trim()}
      {...props}
    />
  );
}
