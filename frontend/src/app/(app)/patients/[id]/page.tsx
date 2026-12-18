"use client";
import Link from "next/link";
import { use } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Patient } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";
import { Badge, Button, Card, CardHeader } from "@/components/ui";
import { StatusBadge } from "@/components/StatusBadges";

export default function PatientPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const { data } = useQuery({ queryKey: ["patient", id], queryFn: () => api<Patient & { assessments: any[] }>(`/api/patients/${id}`) });
  const start = useMutation({ mutationFn: () => api<{ id: string }>("/api/assessments", { method: "POST", json: { patient_id: id } }), onSuccess: (a) => router.push(`/assessments/${a.id}`) });
  if (!data) return null;
  return (
    <div className="space-y-4 p-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-xl font-semibold">{data.full_name}</h1>
          {data.synthetic && <Badge tone="info">synthetic</Badge>}
          <span className="text-sm text-slate-500">{data.hospital_number} · {data.age ?? "?"} y · {data.sex ?? "?"}</span>
          <Button className="ms-auto" onClick={() => start.mutate()}>New PAC</Button>
        </div>
      </Card>
      <Card>
        <CardHeader title="Assessments (repeated assessments are kept separately)" />
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {data.assessments.map((a) => (
            <li key={a.id} className="flex items-center gap-3 px-4 py-2 text-sm">
              <Link href={`/assessments/${a.id}`} className="flex-1 font-medium text-teal-800 hover:underline">{a.procedure || "Procedure not set"}</Link>
              <span>{fmtDateTime(a.scheduled_at)}</span><StatusBadge s={a.status} />
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
