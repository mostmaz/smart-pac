"use client";
import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Row } from "@/lib/types";
import { Card, CardHeader } from "@/components/ui";
import PatientTable from "@/components/PatientTable";

const VIEWS: Record<string, { title: string; filter: (r: Row) => boolean }> = {
  active: { title: "Active assessments", filter: (r) => r.status !== "signed" },
  investigations: { title: "Pending investigations", filter: (r) => r.status !== "signed" && r.pending_investigations > 0 },
  optimisation: { title: "Optimisation queue", filter: (r) => r.status !== "signed" && (r.overall_status === "optimisation_required" || r.overall_status === "unstable_urgent_specialist_review") },
  scheduled: { title: "Scheduled surgery", filter: (r) => !!r.scheduled_at },
  "critical-care": { title: "Critical care planning", filter: (r) => ["HDU", "ICU"].includes(r.suggested_disposition) || ["hdu", "icu"].includes(r.planned_disposition ?? "") },
  completed: { title: "Completed assessments", filter: (r) => r.status === "signed" },
  reports: { title: "Reports (signed)", filter: (r) => r.status === "signed" },
};

export default function Worklist({ params }: { params: Promise<{ kind: string }> }) {
  const { kind } = use(params);
  const v = VIEWS[kind] ?? VIEWS.active;
  const { data } = useQuery({ queryKey: ["dashboard"], queryFn: () => api<{ rows: Row[] }>("/api/dashboard") });
  return (
    <div className="p-4">
      <Card>
        <CardHeader title={v.title} />
        {data && <PatientTable rows={data.rows.filter(v.filter)} showDeadlines={kind === "scheduled" || kind === "active"} />}
      </Card>
    </div>
  );
}
