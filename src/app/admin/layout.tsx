"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, ShieldCheck, Users, Bell, BookOpen } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { usePathname } from "next/navigation";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
    } else if (user.role !== "admin") {
      router.replace("/dashboard");
    }
  }, [loading, user, router]);

  if (loading || !user || user.role !== "admin") {
    return (
      <div className="grid min-h-screen place-items-center bg-background text-sm text-text-secondary">
        Загрузка...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-20 border-b border-border-light bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <Link
              href="/dashboard"
              className="grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-border-light bg-white text-text-secondary shadow-[0_2px_0_0_var(--color-border-light)] transition-all duration-150 hover:-translate-y-0.5"
              aria-label="к сайту"
            >
              <ArrowLeft size={16} />
            </Link>
            <div className="flex items-center gap-2">
              <div className="grid h-8 w-8 place-items-center rounded-lg bg-primary-50 text-primary">
                <ShieldCheck size={16} />
              </div>
              <span className="text-sm font-semibold text-text-primary">Админ-панель</span>
            </div>
          </div>
          <nav className="flex items-center gap-1">
            <Link
              href="/admin"
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                pathname === "/admin"
                  ? "bg-primary-50 text-primary"
                  : "text-text-secondary hover:bg-surface-muted"
              }`}
            >
              Консоль
            </Link>
            <Link
              href="/admin/roles"
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                pathname === "/admin/roles"
                  ? "bg-primary-50 text-primary"
                  : "text-text-secondary hover:bg-surface-muted"
              }`}
            >
              <Users size={13} />
              Администраторы
            </Link>
            <Link
              href="/admin/notifications"
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                pathname === "/admin/notifications"
                  ? "bg-primary-50 text-primary"
                  : "text-text-secondary hover:bg-surface-muted"
              }`}
            >
              <Bell size={13} />
              Уведомления
            </Link>
            <Link
              href="/admin/library"
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                pathname === "/admin/library"
                  ? "bg-primary-50 text-primary"
                  : "text-text-secondary hover:bg-surface-muted"
              }`}
            >
              <BookOpen size={13} />
              Библиотека
            </Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">{children}</main>
    </div>
  );
}
