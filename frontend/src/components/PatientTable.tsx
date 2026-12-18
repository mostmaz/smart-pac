"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { AlertOctagon, ArrowUpDown } from "lucide-react";
import type { Row } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";
import { Badge, Input, Select } from "@/components/ui";
import { OverallBadge, StatusBadge, UrgencyBadge } from "@/components/StatusBadges";

type SortKey = "name" | "scheduled_at" | "urgency" | "asa" | "issues";

export default function PatientTable({ rows, showDeadlines }: { rows: Row[]; showDeadlines?: boolean }) {
  const [q, setQ] = useState("");
  const [urgency, setUrgency] = useState("");
  const [status, setStatus] = useState("");
  const [specialty, setSpecialty] = useState("");
  const [dest, setDest] = useState("");
  const [asa, setAsa] = useState("");
  const [date, setDate] = useState("");
  const [sort, setSort] = useState<{ k: SortKey; dir: 1 | -1 }>({ k: "scheduled_at", dir: 1 });

  const specialties = Array.from(new Set(rows.map((r) => r.specialty).filter(Boolean)));
  const filtered = useMemo(() => {
    const out = rows.filter((r) =>
      (!q || `${r.patient.full_name} ${r.patient.hospital_number} ${r.procedure} ${r.surgeon}`.toLowerCase().includes(q.toLowerCase())) &&
      (!urgency || r.urgency === urgency) && (!status || r.status === status) && (!specialty || r.specialty === specialty) &&
      (!dest || r.suggested_disposition === dest) && (!asa || (r.confirmed_asa ?? r.provisional_asa ?? "").replace("E", "") === asa) &&
      (!date || (r.scheduled_at ?? "").startsWith(date)));
    const val = (r: Row) => ({ name: r.patient.full_name, scheduled_at: r.scheduled_at ?? "9999", urgency: ["emergency", "urgent", "time_sensitive", "elective"].indexOf(r.urgency ?? "elective"), asa: r.confirmed_asa ?? r.provisional_asa ?? "", issues: -(r.unresolved_critical * 10 + r.open_questions) })[sort.k];
    return out.sort((a, b) => (val(a) < val(b) ? -sort.dir : val(a) > val(b) ? sort.dir : 0));
  }, [rows, q, urgency, status, specialty, dest, asa, date, sort]);

  const th = (k: SortKey, text: string) => (
    <th className="px-3 py-2 text-start font-medium">
      <button className="inline-flex min-h-8 items-center gap-1" onClick={() => setSort({ k, dir: sort.k === k ? (-sort.dir as 1 | -1) : 1 })}>{text}<ArrowUpDown className="h-3 w-3" aria-hidden /></button>
    </th>
  );

  return (
    <div>
      <div className="grid grid-cols-2 gap-2 p-3 md:grid-cols-4 xl:grid-cols-7">
        <Input placeholder="Search name, ID, procedure, surgeon" value={q} onChange={(e) => setQ(e.target.value)} className="col-span-2 md:col-span-1 xl:col-span-2" aria-label="Search table" />
        <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="Surgery date" />
        <Select value={urgency} onChange={(e) => setUrgency(e.target.value)} aria-label="Urgency"><option value="">All urgencies</option>{["elective", "time_sensitive", "urgent", "emergency"].map((u) => <option key={u} value={u}>{u}</option>)}</Select>
        <Select value={specialty} onChange={(e) => setSpecialty(e.target.value)} aria-label="Specialty"><option value="">All specialties</option>{specialties.map((s) => <option key={s}>{s}</option>)}</Select>
        <Select value={asa} onChange={(e) => setAsa(e.target.value)} aria-label="ASA"><option value="">All ASA</option>{["I", "II", "III", "IV", "V"].map((s) => <option key={s}>{s}</option>)}</Select>
        <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status"><option value="">All statuses</option>{["draft", "in_progress", "pending_review", "signed"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</Select>
        <Select value={dest} onChange={(e) => setDest(e.target.value)} aria-label="Destination" className="hidden xl:block"><option value="">All destinations</option>{["routine PACU then ward", "extended PACU / monitored ward", "HDU", "ICU"].map((s) => <option key={s}>{s}</option>)}</Select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[960px] text-sm">
          <thead className="bg-slate-50 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            <tr>
              <th className="px-3 py-2 text-start font-medium">ID</th>{th("name", "Patient")}<th className="px-3 py-2 text-start font-medium">Age</th>
              <th className="px-3 py-2 text-start font-medium">Procedure</th>{th("scheduled_at", "Date")}{th("urgency", "Urgency")}{th("asa", "ASA")}
              <th className="px-3 py-2 text-start font-medium">Status</th>{th("issues", "Unresolved")}<th className="px-3 py-2 text-start font-medium">Disposition</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={r.id} className="border-t border-slate-100 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50">
                <td className="px-3 py-2 font-mono text-xs">{r.patient.hospital_number}</td>
                <td className="px-3 py-2"><Link href={`/assessments/${r.id}`} className="font-medium text-teal-800 hover:underline dark:text-teal-300">{r.patient.full_name}</Link>{r.patient.synthetic && <span className="ms-1 text-[10px] text-slate-400">synthetic</span>}</td>
                <td className="px-3 py-2">{r.patient.age ?? "—"}</td>
                <td className="px-3 py-2">{r.procedure || "—"}<div className="text-xs text-slate-500">{r.surgeon}</div>
                  {showDeadlines && r.medication_deadlines.map((m) => m.timeline.map((t) => <div key={m.generic + t.label} className="text-xs text-amber-800">{m.generic}: {t.label} {fmtDateTime(t.at)}</div>))}</td>
                <td className="px-3 py-2 text-xs">{fmtDateTime(r.scheduled_at)}</td>
                <td className="px-3 py-2"><UrgencyBadge u={r.urgency} /></td>
                <td className="px-3 py-2">{r.confirmed_asa ? <Badge tone="teal">{r.confirmed_asa} confirmed</Badge> : r.provisional_asa ? <Badge tone="unknown">{r.provisional_asa} provisional</Badge> : <Badge tone="unknown">—</Badge>}</td>
                <td className="px-3 py-2"><div className="flex flex-col gap-1"><StatusBadge s={r.status} /><OverallBadge s={r.overall_status} /></div></td>
                <td className="px-3 py-2 text-xs">
                  {r.unresolved_critical > 0 && <Badge tone="critical"><AlertOctagon className="h-3 w-3" />{r.unresolved_critical} critical alert{r.unresolved_critical > 1 ? "s" : ""}</Badge>}
                  {r.open_questions > 0 && <div className="mt-1"><Badge tone="warning">{r.open_questions} required question{r.open_questions > 1 ? "s" : ""} open</Badge></div>}
                </td>
                <td className="px-3 py-2 text-xs">{r.planned_disposition ? <Badge tone="teal">{r.planned_disposition} (planned)</Badge> : <span className="text-slate-600">{r.suggested_disposition} <span className="text-slate-400">(suggested)</span></span>}</td>
              </tr>
            ))}
            {filtered.length === 0 && <tr><td colSpan={10} className="px-3 py-8 text-center text-slate-500">No assessments match.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
