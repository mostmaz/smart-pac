import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const HOSPITAL_TZ = "Asia/Baghdad";

export function fmtDateTime(iso?: string | null) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  // Always display in the hospital timezone, whatever the device timezone is.
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: HOSPITAL_TZ });
}

export function label(s?: string | null) {
  return (s ?? "").replace(/_/g, " ");
}
