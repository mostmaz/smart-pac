"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AlertOctagon, BedDouble, CalendarClock, ClipboardList, FileCheck2, FlaskConical, Stethoscope, Wrench } from "lucide-react";
import { api } from "@/lib/api";
import type { Row } from "@/lib/types";
import { Card, CardHeader } from "@/components/ui";
import PatientTable from "@/components/PatientTable";

const COUNTERS = [
  { k: "todays_assessments", label: "Today's assessments", icon: Stethoscope, href: "/worklist/active" },
  { k: "pending_review", label: "Pending review", icon: ClipboardList, href: "/worklist/active" },
  { k: "pending_investigations", label: "Pending investigations", icon: FlaskConical, href: "/worklist/investigations" },
  { k: "optimisation", label: "Optimisation", icon: Wrench, href: "/worklist/optimisation" },
  { k: "critical_alerts", label: "Critical alerts", icon: AlertOctagon, href: "/worklist/active", danger: true },
  { k: "signed_reports", label: "Signed reports", icon: FileCheck2, href: "/worklist/reports" },
  { k: "upcoming_surgery", label: "Upcoming surgery", icon: CalendarClock, href: "/worklist/scheduled" },
  { k: "anticipated_hdu_icu", label: "Anticipated HDU/ICU", icon: BedDouble, href: "/worklist/critical-care" },
];

export default function Dashboard() {
  const { data, isLoading, error } = useQuery({ queryKey: ["dashboard"], queryFn: () => api<{ counters: Record<string, number>; rows: Row[] }>("/api/dashboard") });
  return (
    <div className="space-y-4 p-4">
      <h1 className="text-xl font-semibold">Dashboard</h1>
      {error && <p role="alert" className="text-red-700">Failed to load dashboard: {(error as Error).message}</p>}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        {COUNTERS.map(({ k, label, icon: Icon, href, danger }) => (
          <Link key={k} href={href}>
            <Card className="h-full p-3 hover:border-teal-600">
              <div className="flex items-center justify-between text-xs text-slate-500"><span>{label}</span><Icon className={danger && data?.counters[k] ? "h-4 w-4 text-red-700" : "h-4 w-4 text-teal-700"} aria-hidden /></div>
              <div className={`mt-1 text-2xl font-semibold ${danger && data?.counters[k] ? "text-red-700" : ""}`}>{isLoading ? "…" : data?.counters[k] ?? 0}</div>
            </Card>
          </Link>
        ))}
      </div>
      <Card>
        <CardHeader title="Assessments" action={<span className="text-xs text-slate-500">Completing a form never implies clinical clearance</span>} />
        {data && <PatientTable rows={data.rows} showDeadlines />}
      </Card>
    </div>
  );
}
