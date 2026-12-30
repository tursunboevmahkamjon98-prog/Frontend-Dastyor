"use client";

import { useState, FormEvent, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ChevronRight, LogOut, X, Loader2 } from "lucide-react";
import Art3D, { type Art } from "@/components/Art3D";
import { useAuth } from "@/lib/auth-context";
import { authApi, ApiError, API_ORIGIN } from "@/lib/api";
import { LANGUAGES, LANGUAGE_LABEL_KEYS } from "@/lib/material-types";
import { useT, useLocale } from "@/lib/i18n";
import { localeFromAccountLanguage } from "@/lib/messages";
import PageHeader from "@/components/dashboard/PageHeader";
import BillingLink from "@/components/BillingLink";
import { isStrongPassword, MIN_PASSWORD_LENGTH } from "@/lib/password";

const FIELD =
  "w-full rounded-xl border border-border bg-white px-4 py-2.5 text-sm text-text-primary outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10";
const CARD = "rounded-xl border border-border-light bg-white";
const QUIET_BUTTON =
  "rounded-lg border border-border bg-white px-3.5 py-2 text-sm font-medium text-text-primary transition-colors hover:bg-surface-muted disabled:pointer-events-none disabled:opacity-60";
const BUTTON_3D =
  "w-full rounded-xl py-2.5 text-sm font-semibold disabled:pointer-events-none disabled:opacity-60 btn-3d";

export default function ProfilePage() {
  const t = useT();
  const { locale } = useLocale();
  const { user, logout, setUser } = useAuth();
  const router = useRouter();
  const [passwordOpen, setPasswordOpen] = useState(false);

  if (!user) return null;

  return (
    <div className="mx-auto max-w-5xl px-4 pt-6 sm:px-6 lg:px-8">
      <PageHeader title={t("nav.profile")} />

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
        <section className={`${CARD} divide-y divide-border-light`}>
          <Identity user={user} onSaved={setUser} />

          <SettingRow art="qulf" label={t("profile.password")}>
            <button type="button" onClick={() => setPasswordOpen(true)} className={QUIET_BUTTON}>
              {t("profile.changePassword")}
            </button>
          </SettingRow>

          <SettingRow art="globus" label={t("profile.language")} hint={t("profile.languageHint")}>
            <LanguagePicker current={user.language} onSaved={setUser} />
          </SettingRow>

          {user.role === "admin" && (
            <Link href="/admin" className="flex items-center gap-4 px-5 py-4 text-sm font-medium text-text-primary transition-colors hover:bg-surface-muted">
              <span className="flex-1">{t("profile.adminPanel")}</span>
              <ChevronRight className="h-4 w-4 text-text-tertiary" />
            </Link>
          )}
        </section>

        <aside className="space-y-4">
          <div className={`${CARD} p-5`}>
            <p className="text-sm text-text-secondary">{t("billing.current")}</p>
            <p className="mt-1 whitespace-nowrap text-3xl font-semibold tracking-tight tabular-nums text-text-primary">
              {user.balance_somoni.toFixed(2)}{" "}
              <span className="text-base font-medium text-text-secondary">{t("nav.somoni")}</span>
            </p>
            <BillingLink className="mt-4 block rounded-lg px-4 py-2.5 text-center text-sm font-semibold btn-3d">
              {t("profile.topUp")}
            </BillingLink>
          </div>

          <button
            type="button"
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className={`${QUIET_BUTTON} flex w-full items-center justify-center gap-2 py-2.5`}
          >
            <LogOut className="h-4 w-4 text-text-tertiary" />
            {t("profile.logout")}
          </button>

          <p className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs text-text-tertiary">
            <Link href="/terms" className="first-letter:uppercase hover:text-text-primary hover:underline">
              {t("register.terms")}
            </Link>
            <Link href="/privacy" className="first-letter:uppercase hover:text-text-primary hover:underline">
              {locale === "ru" ? "Политика конфиденциальности" : t("register.privacy")}
            </Link>
          </p>
        </aside>
      </div>

      {passwordOpen && <PasswordModal onClose={() => setPasswordOpen(false)} />}
    </div>
  );
}


function Identity({
  user,
  onSaved,
}: {
  user: import("@/lib/api").UserOut;
  onSaved: (u: import("@/lib/api").UserOut) => void;
}) {
  const t = useT();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const src = user.avatar_url ? (user.avatar_url.startsWith("http") ? user.avatar_url : `${API_ORIGIN}${user.avatar_url}`) : null;
  const initials = user.full_name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");

  async function onFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; 
    if (!file) return;
    setError(null);
    setBusy(true);
    try {
      const updated = await authApi.uploadAvatar(file);
      onSaved(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("profile.photoUploadFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function onRemove() {
    setError(null);
    setBusy(true);
    try {
      const updated = await authApi.deleteAvatar();
      onSaved(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("profile.photoRemoveFailed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3 p-5">
      <div className="relative flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-surface-muted text-xl font-semibold text-text-secondary">
        {src ? <img src={src} alt="" className="h-full w-full object-cover" /> : initials || "?"}
        {busy && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/40">
            <Loader2 className="h-5 w-5 animate-spin text-white" />
          </div>
        )}
      </div>
      <div className="min-w-0 flex-1 basis-40">
        <h2 className="break-words text-lg font-semibold leading-snug text-text-primary">{user.full_name}</h2>
        <p className="break-words text-sm text-text-secondary">{user.phone ?? user.email}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {src && (
          <button
            type="button"
            onClick={onRemove}
            disabled={busy}
            className="rounded-lg px-3 py-2 text-sm text-text-secondary transition-colors hover:bg-surface-muted disabled:pointer-events-none disabled:opacity-60"
          >
            {t("profile.removePhoto")}
          </button>
        )}
        <button type="button" onClick={() => fileInputRef.current?.click()} disabled={busy} className={QUIET_BUTTON}>
          {t("profile.changePhoto")}
        </button>
        <input ref={fileInputRef} type="file" accept=".jpg,.jpeg,.png,.webp" className="hidden" onChange={onFileChange} />
      </div>
      {error && <p role="alert" className="w-full text-sm text-primary-dark">{error}</p>}
    </div>
  );
}

function SettingRow({ art, label, hint, children }: {
  art: Art;
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4">
      <Art3D name={art} size={32} />
      <div className={`min-w-0 flex-1 ${hint ? "basis-40" : "basis-16"}`}>
        <p className="text-sm font-medium text-text-primary">{label}</p>
        {hint && <p className="mt-0.5 text-xs leading-5 text-text-tertiary">{hint}</p>}
      </div>
      {children}
    </div>
  );
}

function ModalShell({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="fixed inset-0 z-30 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4">
      <div className="w-full max-w-sm rounded-t-3xl bg-white p-6 sm:rounded-xl">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-bold text-text-primary">{title}</h2>
          <button onClick={onClose} className="text-text-tertiary">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

function PasswordModal({ onClose }: { onClose: () => void }) {
  const t = useT();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!isStrongPassword(next)) {
      setError(t("register.passwordTooShort"));
      return;
    }
    setSubmitting(true);
    try {
      await authApi.changePassword(current, next);
      setSuccess(true);
      setTimeout(onClose, 1200);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <ModalShell title={t("profile.changePassword")} onClose={onClose}>
      {success ? (
        <p className="rounded-xl bg-primary-50 px-4 py-3 text-sm text-primary-dark">{t("profile.passwordChanged")}</p>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          {error && <div className="rounded-xl bg-primary-50 px-4 py-3 text-sm text-primary-dark">{error}</div>}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-text-secondary">{t("profile.currentPassword")}</label>
            <input type="password" required value={current} onChange={(e) => setCurrent(e.target.value)} className={FIELD} />
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-text-secondary">{t("forgot.newPassword")}</label>
            <input type="password" required minLength={MIN_PASSWORD_LENGTH} value={next} onChange={(e) => setNext(e.target.value)} className={FIELD} />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className={BUTTON_3D}
          >
            {submitting ? t("profile.saving") : t("profile.save")}
          </button>
        </form>
      )}
    </ModalShell>
  );
}

function LanguagePicker({
  current,
  onSaved,
}: {
  current: string;
  onSaved: (u: import("@/lib/api").UserOut) => void;
}) {
  const t = useT();
  const { setLocale } = useLocale();
  const [saving, setSaving] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  async function pick(lang: string) {
    if (lang === current) return;
    setFailed(false);
    setSaving(lang);
    try {
      onSaved(await authApi.updateMe({ language: lang }));
      setLocale(localeFromAccountLanguage(lang));
    } catch {
      setFailed(true);
    } finally {
      setSaving(null);
    }
  }

  return (
    <div className="w-full sm:w-auto">
      <div role="group" aria-label={t("profile.language")} className="flex rounded-lg bg-surface-muted p-1">
        {LANGUAGES.map((lang) => (
          <button
            key={lang}
            type="button"
            aria-pressed={current === lang}
            onClick={() => pick(lang)}
            disabled={saving !== null}
            className={`flex-1 whitespace-nowrap rounded-md px-1.5 py-1.5 text-[13px] transition-colors min-[380px]:px-3 min-[380px]:text-sm ${
              current === lang
                ? "bg-white font-medium text-text-primary shadow-sm"
                : "text-text-secondary hover:text-text-primary"
            } ${saving === lang ? "opacity-50" : ""}`}
          >
            {LANGUAGE_LABEL_KEYS[lang] ? t(LANGUAGE_LABEL_KEYS[lang]) : lang}
          </button>
        ))}
      </div>
      {failed && <p role="alert" className="mt-2 text-xs text-primary-dark">{t("common.error")}</p>}
    </div>
  );
}
