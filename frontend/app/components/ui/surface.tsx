import * as React from "react";

type SurfaceVariant = "default" | "subtle" | "elevated";

export interface SurfaceProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: SurfaceVariant;
  padding?: "none" | "sm" | "md" | "lg";
}

const variants: Record<SurfaceVariant, string> = {
  default: "border border-border bg-surface",
  subtle: "border border-border bg-surface-secondary",
  elevated: "border border-border bg-surface-elevated shadow-[var(--shadow-soft)]",
};

const paddings = {
  none: "p-0",
  sm: "p-3",
  md: "p-4 sm:p-5",
  lg: "p-5 sm:p-7",
};

export function Surface({
  className = "",
  variant = "default",
  padding = "md",
  ...props
}: SurfaceProps) {
  return (
    <div
      className={`rounded-card ${variants[variant]} ${paddings[padding]} ${className}`.trim()}
      {...props}
    />
  );
}
