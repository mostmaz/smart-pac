import { AlertOctagon, AlertTriangle, CheckCircle2, HelpCircle, Info } from "lucide-react";
import { Badge, type Tone } from "@/components/ui";

export const OVERALL: Record<string, { tone: Tone; text: string; Icon: typeof Info }> = {
  unstable_urgent_specialist_review: { tone: "critical", text: "Unstable – urgent specialist review", Icon: AlertOctagon },
  optimisation_required: { tone: "warning", text: "Optimisation required", Icon: AlertTriangle },
  further_information_required: { tone: "unknown", text: "Further information required", Icon: HelpCircle },
  no_major_unresolved_issue_identified: { tone: "info", text: "No major unresolved issue identified", Icon: Info },
};

export function OverallBadge({ s }: { s: string }) {
  const o = OVERALL[s] ?? { tone: "unknown" as Tone, text: s, Icon: HelpCircle };
  return <Badge tone={o.tone}><o.Icon className="h-3.5 w-3.5" aria-hidden />{o.text}</Badge>;
}

export function StatusBadge({ s }: { s: string }) {
  if (s === "signed") return <Badge tone="done"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden />Signed</Badge>;
  return <Badge tone="unknown">{s.replace(/_/g, " ")}</Badge>;
}

export function UrgencyBadge({ u }: { u: string | null }) {
  if (!u) return <Badge tone="unknown"><HelpCircle className="h-3.5 w-3.5" />unknown</Badge>;
  const tone: Tone = u === "emergency" ? "critical" : u === "urgent" ? "warning" : u === "time_sensitive" ? "info" : "unknown";
  return <Badge tone={tone}>{u.replace("_", "-")}</Badge>;
}
