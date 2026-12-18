"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FilePlus2, UserPlus } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { Patient } from "@/lib/types";
import { Button, Card, CardHeader, Input, Select } from "@/components/ui";

const schema = z.object({
  hospital_number: z.string().min(1, "Required").max(64),
  full_name: z.string().min(1, "Required").max(200),
  date_of_birth: z.string().optional(),
  sex: z.enum(["F", "M", ""]).optional(),
});
type F = z.infer<typeof schema>;

function PatientsInner() {
  const sp = useSearchParams();
  const router = useRouter();
  const qc = useQueryClient();
  const [q, setQ] = useState(sp.get("q") ?? "");
  const [showNew, setShowNew] = useState(sp.get("new") === "1");
  const { data } = useQuery({ queryKey: ["patients", q], queryFn: () => api<Patient[]>(`/api/patients?q=${encodeURIComponent(q)}`) });
  const form = useForm<F>({ resolver: zodResolver(schema), defaultValues: { sex: "" } });

  const startPac = useMutation({
    mutationFn: (patient_id: string) => api<{ id: string }>("/api/assessments", { method: "POST", json: { patient_id } }),
    onSuccess: (a) => router.push(`/assessments/${a.id}`),
  });
  const create = useMutation({
    mutationFn: (v: F) => api<Patient>("/api/patients", { method: "POST", json: { ...v, sex: v.sex || null, date_of_birth: v.date_of_birth || null } }),
    onSuccess: (p) => { qc.invalidateQueries({ queryKey: ["patients"] }); startPac.mutate(p.id); },
    onError: (e) => form.setError("hospital_number", { message: e instanceof ApiError ? e.message : "Failed" }),
  });

  return (
    <div className="space-y-4 p-4">
      <div className="flex items-center justify-between"><h1 className="text-xl font-semibold">Patients</h1><Button onClick={() => setShowNew(!showNew)}><UserPlus className="h-4 w-4" />Register patient</Button></div>
      {showNew && (
        <Card>
          <CardHeader title="Register patient and start a new PAC" />
          <form onSubmit={form.handleSubmit((v) => create.mutate(v))} className="grid gap-3 p-4 md:grid-cols-5">
            <label className="text-sm">Hospital number<Input {...form.register("hospital_number")} /><span className="text-xs text-red-700">{form.formState.errors.hospital_number?.message}</span></label>
            <label className="text-sm md:col-span-2">Full name<Input {...form.register("full_name")} /><span className="text-xs text-red-700">{form.formState.errors.full_name?.message}</span></label>
            <label className="text-sm">Date of birth<Input type="date" {...form.register("date_of_birth")} /></label>
            <label className="text-sm">Gender<Select {...form.register("sex")}><option value="">Unknown</option><option value="F">F</option><option value="M">M</option></Select></label>
            <div className="md:col-span-5"><Button disabled={create.isPending}><FilePlus2 className="h-4 w-4" />Register and open PAC</Button>
              <p className="mt-2 text-xs text-slate-500">Development builds must use synthetic patients only.</p></div>
          </form>
        </Card>
      )}
      <Card>
        <div className="p-3"><Input placeholder="Search by name or hospital number" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search patients" /></div>
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {data?.map((p) => (
            <li key={p.id} className="flex items-center gap-3 px-4 py-2">
              <span className="w-24 font-mono text-xs">{p.hospital_number}</span>
              <Link href={`/patients/${p.id}`} className="flex-1 font-medium text-teal-800 hover:underline dark:text-teal-300">{p.full_name}</Link>
              <span className="text-sm text-slate-500">{p.age ?? "—"} y · {p.sex ?? "?"}</span>
              <Button size="sm" variant="outline" onClick={() => startPac.mutate(p.id)}>New PAC</Button>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

export default function Patients() {
  return <Suspense><PatientsInner /></Suspense>;
}
