import type { ReactNode } from "react";

type TemplateProps = {
  children: ReactNode;
};

export default function Template({ children }: TemplateProps) {
  return (
    <div
      id="page-content"
      tabIndex={-1}
      className="route-transition min-h-0 flex-1"
    >
      {children}
    </div>
  );
}
