"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, BookOpen, FileText, Send, ShieldCheck, Users } from "lucide-react";
import { useAuth } from "@/lib/auth-context";

const ITEMS = [
  { href: "/admin", label: "Пользователи", short: "Люди", icon: Users },
  { href: "/admin/materials", label: "Материалы", short: "Материалы", icon: FileText },
  { href: "/admin/notifications", label: "Рассылка", short: "Рассылка", icon: Send },
  { href: "/admin/library", label: "Библиотека", short: "Книги", icon: BookOpen },
  { href: "/admin/roles", label: "Администраторы", short: "Админы", icon: ShieldCheck },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const allowed = !loading && user?.role === "admin";

  useEffect(() => {
    if (loading || allowed) return;
    router.replace(user ? "/dashboard" : "/login");
  }, [loading, allowed, user, router]);

  if (!allowed) {
    return <div className="cabinet grid min-h-screen place-items-center bg-background text-sm text-text-secondary">Загрузка…</div>;
  }

  return (
    <div className="cabinet min-h-screen bg-background">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-56 flex-col overflow-y-auto border-r border-border-light bg-white lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/rahnamo-mark-tight.png" alt="" className="h-9 w-auto" />
          <span className="leading-tight">
            <span className="block text-base font-bold text-text-primary">Rahnamo</span>
            <span className="block text-xs text-text-tertiary">Админ-панель</span>
          </span>
        </div>
        <nav className="flex flex-1 flex-col gap-1 px-3">
          {ITEMS.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} aria-current={pathname === href ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${
                pathname === href ? "bg-primary-50 font-semibold text-primary-dark" : "font-medium text-text-secondary hover:bg-surface-muted hover:text-text-primary"}`}>
              <Icon className="h-[18px] w-[18px] shrink-0" />{label}
            </Link>
          ))}
        </nav>
        <Link href="/dashboard" className="m-3 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-text-secondary transition hover:bg-surface-muted hover:text-text-primary">
          <ArrowLeft className="h-[18px] w-[18px]" /> Вернуться на сайт
        </Link>
      </aside>

      <div className="flex items-center gap-2 border-b border-border-light bg-white px-2 py-1.5 lg:hidden">
        <Link href="/dashboard" aria-label="Вернуться на сайт" className="grid h-10 w-10 place-items-center rounded-lg text-text-secondary"><ArrowLeft className="h-5 w-5" /></Link>
        <span className="text-sm font-semibold text-text-primary">Админ-панель</span>
      </div>

      <main className="pb-24 lg:pb-10 lg:pl-56">{children}</main>

      <nav className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-5 border-t border-border-light bg-white lg:hidden">
        {ITEMS.map(({ href, short, icon: Icon }) => (
          <Link key={href} href={href} aria-current={pathname === href ? "page" : undefined}
            className={`flex min-w-0 flex-col items-center gap-1 py-2.5 text-[11px] font-medium ${pathname === href ? "text-primary" : "text-text-tertiary"}`}>
            <Icon className="h-5 w-5" />{short}
          </Link>
        ))}
      </nav>
    </div>
  );
}
