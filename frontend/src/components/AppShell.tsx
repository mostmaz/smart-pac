"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Activity, Bell, BookOpen, CalendarClock, ClipboardList, FilePlus2, FileText, FlaskConical, LayoutDashboard, LogOut, Menu, Moon, Settings, ShieldCheck, Stethoscope, Sun, Users, Wrench, BedDouble, CheckCircle2, Search } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { getUser, setSession } from "@/lib/api";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", key: "dashboard", icon: LayoutDashboard },
  { href: "/patients", key: "patients", icon: Users },
  { href: "/patients?new=1", key: "newPac", icon: FilePlus2 },
  { href: "/worklist/active", key: "active", icon: ClipboardList },
  { href: "/worklist/investigations", key: "pendingInv", icon: FlaskConical },
  { href: "/worklist/optimisation", key: "optimisation", icon: Wrench },
  { href: "/worklist/scheduled", key: "scheduled", icon: CalendarClock },
  { href: "/worklist/critical-care", key: "criticalCare", icon: BedDouble },
  { href: "/worklist/completed", key: "completed", icon: CheckCircle2 },
  { href: "/worklist/reports", key: "reports", icon: FileText },
  { href: "/guidelines", key: "guidelines", icon: BookOpen },
  { href: "/admin", key: "admin", icon: ShieldCheck },
] as const;

export default function AppShell({ children }: { children: React.ReactNode }) {
  const { t, lang, setLang } = useI18n();
  const path = usePathname();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [user, setUser] = useState<ReturnType<typeof getUser>>(null);
  const [q, setQ] = useState("");

  useEffect(() => {
    const u = getUser();
    if (!u) router.replace("/login");
    setUser(u);
    setDark(localStorage.getItem("smartpac_dark") === "1");
  }, [router]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("smartpac_dark", dark ? "1" : "0");
  }, [dark]);

  if (!user) return null;

  const nav = (
    <nav className="flex flex-col gap-0.5 p-2" aria-label="Main">
      {NAV.map(({ href, key, icon: Icon }) => {
        const active = href === "/" ? path === "/" : path.startsWith(href.split("?")[0]) && href.split("?")[0] !== "/";
        return (
          <Link key={key} href={href} onClick={() => setMobileOpen(false)}
            className={cn("flex h-11 items-center gap-3 rounded-lg px-3 text-sm text-slate-300 hover:bg-white/10 hover:text-white", active && key !== "newPac" && "bg-teal-700 text-white")}
            title={t(key)}>
            <Icon className="h-5 w-5 shrink-0" aria-hidden />
            {!collapsed && <span className="truncate">{t(key)}</span>}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen">
      <aside className={cn("sticky top-0 hidden h-screen shrink-0 flex-col bg-[#0F172A] lg:flex", collapsed ? "w-16" : "w-60")}>
        <div className="flex h-14 items-center gap-2 px-4 text-white">
          <Stethoscope className="h-6 w-6 text-teal-400" aria-hidden />
          {!collapsed && <span className="font-semibold">Smart PAC</span>}
        </div>
        <div className="flex-1 overflow-y-auto">{nav}</div>
        <button className="m-2 flex h-11 items-center justify-center rounded-lg text-slate-400 hover:bg-white/10" onClick={() => setCollapsed(!collapsed)} aria-label="Collapse sidebar">
          <Menu className="h-5 w-5" />
        </button>
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={() => setMobileOpen(false)}>
          <aside className="h-full w-64 bg-[#0F172A]" onClick={(e) => e.stopPropagation()}>{nav}</aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-slate-200 bg-white px-3 dark:border-slate-800 dark:bg-slate-950">
          <button className="flex h-11 w-11 items-center justify-center rounded-lg lg:hidden" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <div className="hidden text-sm font-semibold text-slate-700 sm:block dark:text-slate-200">Demo Hospital</div>
          <form className="relative ms-2 max-w-sm flex-1" onSubmit={(e) => { e.preventDefault(); router.push(`/patients?q=${encodeURIComponent(q)}`); }}>
            <Search className="pointer-events-none absolute start-3 top-3 h-4 w-4 text-slate-400" aria-hidden />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("search")} aria-label={t("search")}
              className="h-10 w-full rounded-lg border border-slate-200 bg-slate-50 ps-9 pe-3 text-sm dark:border-slate-800 dark:bg-slate-900" />
          </form>
          <div className="ms-auto flex items-center gap-1">
            <Link href="/worklist/active" className="flex h-11 w-11 items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="Notifications"><Bell className="h-5 w-5" /></Link>
            <button className="h-11 rounded-lg px-2 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800" onClick={() => setLang(lang === "en" ? "ar" : "en")} aria-label="Language">{lang === "en" ? "عربي" : "EN"}</button>
            <button className="flex h-11 w-11 items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800" onClick={() => setDark(!dark)} aria-label="Toggle dark mode">{dark ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}</button>
            <Link href="/admin" className="flex h-11 w-11 items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="Settings"><Settings className="h-5 w-5" /></Link>
            <div className="hidden ps-2 text-end text-xs leading-tight md:block">
              <div className="font-medium">{user.full_name}</div>
              <div className="text-slate-500">{user.role}</div>
            </div>
            <button className="flex h-11 w-11 items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800" onClick={() => { setSession(null); router.replace("/login"); }} aria-label={t("logout")}><LogOut className="h-5 w-5" /></button>
          </div>
        </header>
        <div className="no-print flex items-center gap-2 bg-amber-100 px-4 py-1 text-xs font-medium text-amber-900"><Activity className="h-3.5 w-3.5" aria-hidden />{t("prototype")}</div>
        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
