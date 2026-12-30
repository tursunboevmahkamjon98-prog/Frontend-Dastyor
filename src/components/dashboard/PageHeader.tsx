import type { ReactNode } from "react";

/** Title row of a cabinet page. The right padding keeps it clear of the
 *  notification bell, which is fixed in the top right corner. */
export default function PageHeader({ title, subtitle, action }: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <header className="mb-5 flex flex-wrap items-center justify-between gap-3 pr-14">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold tracking-tight text-text-primary sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-0.5 text-sm text-text-secondary">{subtitle}</p>}
      </div>
      {action}
    </header>
  );
}
