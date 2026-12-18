"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { fmtDateTime } from "@/lib/utils";
import { Card, CardHeader } from "@/components/ui";

export default function Admin() {
  const { data, error } = useQuery({ queryKey: ["audit"], queryFn: () => api<any[]>("/api/audit") });
  return (
    <div className="p-4">
      <Card>
        <CardHeader title="Audit log (append-only)" />
        {error && <p className="p-4 text-sm text-red-700">{(error as Error).message}</p>}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[700px] text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800"><tr>{["Time", "User", "Action", "Entity", "Detail"].map((h) => <th key={h} className="px-3 py-2 text-start">{h}</th>)}</tr></thead>
            <tbody>{data?.map((l, i) => (
              <tr key={i} className="border-t border-slate-100 dark:border-slate-800"><td className="px-3 py-1.5">{fmtDateTime(l.at)}</td><td className="px-3 py-1.5 font-mono">{l.user_id?.slice(0, 8) ?? "—"}</td><td className="px-3 py-1.5">{l.action}</td><td className="px-3 py-1.5">{l.entity_type} {l.entity_id.slice(0, 12)}</td><td className="px-3 py-1.5 font-mono">{JSON.stringify(l.detail).slice(0, 120)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
