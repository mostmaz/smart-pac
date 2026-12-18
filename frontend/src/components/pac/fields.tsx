"use client";
import { cn } from "@/lib/utils";
import type { Tri } from "@/lib/types";

/** Tri-state toggle using the chart's own notation: +ve / -ve / ? (unknown). Unknown is never treated as negative. */
export function TriToggle({ value, onChange, label }: { value: Tri; onChange: (v: Tri) => void; label: string }) {
  const opts: { v: Tri; t: string; cls: string }[] = [
    { v: "present", t: "+ve", cls: "bg-red-600 text-white border-red-700" },
    { v: "absent", t: "−ve", cls: "bg-slate-700 text-white border-slate-800" },
    { v: "unknown", t: "?", cls: "bg-slate-200 text-slate-700 border-slate-400" },
  ];
  return (
    <div role="radiogroup" aria-label={label} className="ms-auto inline-flex shrink-0 overflow-hidden rounded-md border border-slate-400">
      {opts.map((o) => (
        <button
          key={o.v}
          type="button"
          role="radio"
          aria-checked={value === o.v}
          onClick={() => onChange(o.v)}
          className={cn("h-8 min-w-9 px-1.5 text-xs font-semibold", value === o.v ? o.cls : "bg-white text-slate-500 hover:bg-slate-100")}
        >
          {o.t}
        </button>
      ))}
    </div>
  );
}

export function YNU({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  return (
    <TriToggle label={label} value={value === "yes" ? "present" : value === "no" ? "absent" : "unknown"} onChange={(t) => onChange(t === "present" ? "yes" : t === "absent" ? "no" : "unknown")} />
  );
}

export function Cell({ label, children, className, span = 1 }: { label?: string; children?: React.ReactNode; className?: string; span?: number }) {
  return (
    <div className={cn("pac-cell", className)} style={{ gridColumn: `span ${span} / span ${span}` }}>
      {label && <span className="lbl">{label}</span>}
      {children}
    </div>
  );
}

export function NumIn({ value, onChange, label, step = "any", unit, min, max }: { value: number | null | undefined; onChange: (v: number | null) => void; label: string; step?: string; unit?: string; min?: number; max?: number }) {
  return (
    <>
      <input
        type="number"
        inputMode="decimal"
        aria-label={label}
        step={step}
        min={min}
        max={max}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
      />
      {unit && <span className="lbl text-xs">{unit}</span>}
    </>
  );
}

export function TxtIn({ value, onChange, label, placeholder }: { value: string | null | undefined; onChange: (v: string) => void; label: string; placeholder?: string }) {
  return <input type="text" aria-label={label} placeholder={placeholder} value={value ?? ""} onChange={(e) => onChange(e.target.value)} />;
}

export function SectionTab({ children, id }: { children: React.ReactNode; id?: string }) {
  return (
    <div id={id} className="mt-4 scroll-mt-28">
      <span className="pac-tab">{children}</span>
    </div>
  );
}
