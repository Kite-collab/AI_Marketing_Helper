import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(value?: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function confidenceBadgeColor(label?: string): string {
  switch ((label ?? "").toLowerCase()) {
    case "high":
      return "bg-emerald-500/10 text-emerald-400 border-emerald-500/25";
    case "moderate":
    case "medium":
      return "bg-amber-500/10 text-amber-400 border-amber-500/25";
    case "low":
      return "bg-red-500/10 text-red-400 border-red-500/25";
    case "insufficient":
      return "bg-slate-700/40 text-slate-300 border-slate-600/40";
    default:
      return "bg-blue-500/10 text-blue-400 border-blue-500/25";
  }
}
