
import type { ReactNode } from "react";

type AuthLayoutProps = {
  title: string;
  description: string;
  children: ReactNode;
  footer?: ReactNode;
};

export default function AuthLayout({
  title,
  description,
  children,
  footer,
}: AuthLayoutProps) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-5 py-12 text-foreground">
      <div className="w-full max-w-md space-y-8">
        <div className="space-y-3 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-border bg-surface text-lg font-bold text-accent">
            N
          </div>

          <div className="space-y-2">
            <h1 className="text-2xl font-semibold tracking-tight">
              {title}
            </h1>
            <p className="text-sm leading-6 text-text-secondary">
              {description}
            </p>
          </div>
        </div>

        <section className="rounded-2xl border border-border bg-surface p-6 shadow-sm sm:p-8">
          {children}
        </section>

        {footer && (
          <div className="text-center text-sm text-text-secondary">
            {footer}
          </div>
        )}
      </div>
    </main>
  );
}
