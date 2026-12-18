"use client";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { api } from "@/lib/api";
import type { Source } from "@/lib/types";
import { Badge, Card, CardHeader } from "@/components/ui";

export default function Guidelines() {
  const { data } = useQuery({ queryKey: ["guidelines"], queryFn: () => api<{ sources: Source[]; engine_versions: Record<string, string>; note: string }>("/api/guidelines") });
  return (
    <div className="space-y-4 p-4">
      <h1 className="text-xl font-semibold">Guidelines & evidence registry</h1>
      {data && (
        <>
          <Card className="border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">{data.note}</Card>
          <Card>
            <CardHeader title="Sources referenced by rules and calculators" />
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.sources.map((s, i) => (
                <li key={i} className="flex flex-wrap items-center gap-2 px-4 py-3 text-sm">
                  <span className="font-medium">{s.org}</span><span>{s.title}</span>{s.year && <span className="text-slate-500">({s.year})</span>}
                  {s.verified ? <Badge tone="done">verified</Badge> : <Badge tone="warning">not verified</Badge>}
                  {s.url && <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-teal-700 hover:underline">source<ExternalLink className="h-3 w-3" /></a>}
                </li>
              ))}
            </ul>
          </Card>
          <Card><CardHeader title="Engine versions (stored with every signed report)" /><pre className="p-4 text-xs">{JSON.stringify(data.engine_versions, null, 2)}</pre></Card>
        </>
      )}
    </div>
  );
}
