"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { LogOut, Plus, WifiOff } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { useOnlineStatus } from "@/lib/use-online-status";
import { markBackNavigationListener } from "@/lib/back-navigation";
import { API_ORIGIN } from "@/lib/api";
import { useT, useAccountLocale } from "@/lib/i18n";
import type { MessageKey } from "@/lib/messages";
import Art3D, { type Art } from "@/components/Art3D";
import BillingLink from "@/components/BillingLink";
import NotificationBell from "@/components/NotificationBell";

type NavItem = { href: string; labelKey: MessageKey; art: Art; exact?: boolean; external?: boolean };


const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", labelKey: "nav.home", art: "uy", exact: true },
  { href: "/dashboard/materials", labelKey: "nav.materials", art: "papka" },
  { href: "/dashboard/lessons", labelKey: "nav.lessons", art: "kutubxona" },
  { href: "/dashboard/create", labelKey: "nav.create", art: "step2" },
  { href: "/dashboard/profile", labelKey: "nav.profile", art: "profil" },
];


const CREATE_ITEM = NAV_ITEMS.find((i) => i.href === "/dashboard/create")!;
const GAME_ITEM: NavItem = {
  href: "https://zehn.rahnamo.tj/",
  labelKey: "landing.feature.igra.title",
  art: "igra",
  external: true,
};
const SIDEBAR_ITEMS = NAV_ITEMS.filter((i) => i !== CREATE_ITEM).flatMap((item) =>
  item.href === "/dashboard/profile" ? [GAME_ITEM, item] : [item]
);



function isActive(pathname: string, href: string, exact?: boolean) {
  return exact ? pathname === href : pathname.startsWith(href);
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const t = useT();
  const { user, loading, logout } = useAuth();
  useAccountLocale(user?.language);
  const router = useRouter();
  const pathname = usePathname();
  const online = useOnlineStatus();
  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  
  
  
  
  
  
  useEffect(() => markBackNavigationListener(), []);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <p className="text-text-secondary">{t("common.loading")}</p>
      </div>
    );
  }

  const avatar = user.avatar_url ? `${API_ORIGIN}${user.avatar_url}` : null;

  return (
    <div className="cabinet min-h-screen bg-background">
      <NotificationBell />
      {!online && (
        <div className="sticky top-0 z-30 flex items-center justify-center gap-2 bg-primary px-4 py-2.5 text-center text-sm font-medium text-white">
          <WifiOff className="h-4 w-4 shrink-0" />
          {t("common.offline")}
        </div>
      )}

      {}
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col overflow-y-auto border-r border-border-light bg-white lg:flex">
        <Link href="/dashboard" className="flex items-center gap-2.5 px-5 py-3.5">
          {}
          <img src="/brand/rahnamo-mark-tight.png" alt="" className="h-9 w-auto" />
          <span className="text-lg font-bold text-text-primary">Rahnamo</span>
        </Link>

        {}
        <Link
          href={CREATE_ITEM.href}
          className="mx-3 mb-4 flex items-center justify-center gap-2 rounded-lg px-3 py-2.5 text-sm font-semibold btn-3d"
        >
          <Plus className="h-4 w-4 shrink-0" strokeWidth={2.5} />
          {t(CREATE_ITEM.labelKey)}
        </Link>

        <nav className="flex flex-1 shrink-0 flex-col gap-1 px-3">
          {SIDEBAR_ITEMS.map(({ href, labelKey, art, exact, external }) => {
            const active = !external && isActive(pathname, href, exact);
            const className = `flex items-center gap-3 rounded-lg px-3 py-1 text-sm transition ${
              active
                ? "bg-primary-50 font-semibold text-primary-dark"
                : "font-medium text-text-secondary hover:bg-surface-muted hover:text-text-primary"
            }`;
            const content = <><Art3D name={art} size={28} />{t(labelKey)}</>;
            return external ? (
              <a key={href} href={href} className={className}>{content}</a>
            ) : (
              <Link key={href} href={href} className={className}>{content}</Link>
            );
          })}
        </nav>

        {}
        <BillingLink
          className="mx-3 mb-3 flex shrink-0 items-center gap-3 rounded-lg border border-border-light bg-white px-3 py-2.5 transition hover:bg-surface-muted transition-all duration-150"
        >
          <Art3D name="hamyon" size={36} />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[11px] text-text-tertiary">{t("nav.balance")}</span>
            <span className="block truncate text-sm font-bold text-text-primary">
              {user.balance_somoni.toFixed(2)} {t("nav.somoni")}
            </span>
          </span>
          <span title={t("profile.topUp")} className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-border text-text-secondary">
            <Plus className="h-4 w-4" />
            <span className="sr-only">{t("profile.topUp")}</span>
          </span>
        </BillingLink>

        {}
        <div className="mx-3 mb-3 flex shrink-0 items-center gap-1">
        <Link
          href="/dashboard/profile"
          className="flex min-w-0 flex-1 items-center gap-2.5 rounded-xl px-2 py-2 transition hover:bg-surface-muted"
        >
          {avatar ? (
            
            <img src={avatar} alt="" className="h-9 w-9 shrink-0 rounded-full object-cover" />
          ) : (
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-50 text-sm font-semibold text-primary">
              {user.full_name.trim().charAt(0).toUpperCase()}
            </span>
          )}
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium text-text-primary">{user.full_name}</span>
            <span className="block truncate text-xs text-text-tertiary">{user.phone ?? user.email}</span>
          </span>
        </Link>

        <button
          type="button"
          onClick={() => {
            logout();
            router.replace("/login");
          }}
          aria-label={t("profile.logout")}
          title={t("profile.logout")}
          className="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-text-secondary transition hover:bg-surface-muted hover:text-text-primary"
        >
          <LogOut className="h-4 w-4" />
        </button>
        </div>
      </aside>

      {}
      <main className="pb-20 lg:pb-10 lg:pl-60">{children}</main>

      <nav className="fixed inset-x-0 bottom-0 z-20 border-t border-border-light bg-white/95 backdrop-blur lg:hidden">
        <div className="mx-auto flex max-w-md items-center justify-around px-2 py-2 sm:max-w-lg">
          {NAV_ITEMS.map(({ href, labelKey, art, exact }) => {
            const active = isActive(pathname, href, exact);
            return (
              <Link
                key={href}
                href={href}
                className={`flex flex-col items-center gap-0.5 rounded-xl px-2.5 py-1 text-xs font-medium transition ${
                  active ? "text-primary" : "text-text-tertiary"
                }`}
              >
                <Art3D name={art} size={28} />
                {t(labelKey)}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
