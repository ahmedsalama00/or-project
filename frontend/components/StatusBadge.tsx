"use client";
import type { SolverStatus } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";
const MAP: Record<SolverStatus, { c: string; ar: string; en: string }> = {
  OPTIMAL: { c: "bg-green-100 text-green-800", ar: "خطة مثلى", en: "Optimal plan" },
  FEASIBLE: { c: "bg-blue-100 text-blue-800", ar: "خطة صالحة (الأمثلية غير مثبتة)", en: "Feasible plan — optimality not proven" },
  TIME_LIMIT: { c: "bg-orange-100 text-orange-800", ar: "توقف عند حد الوقت", en: "Stopped at time limit" },
  INFEASIBLE: { c: "bg-red-100 text-red-800", ar: "لا توجد خطة ممكنة", en: "No feasible plan" },
  UNBOUNDED: { c: "bg-red-100 text-red-800", ar: "خطأ في النموذج — قيد ناقص", en: "Model error — missing limit" },
  ERROR: { c: "bg-gray-200 text-gray-800", ar: "خطأ تقني", en: "Technical error" },
};
export default function StatusBadge({ status }: { status: SolverStatus }) {
  const { lang } = useLang();
  const m = MAP[status];
  return <span className={`inline-block rounded-full px-3 py-1 text-sm font-semibold ${m.c}`}>{tr(lang, m.ar, m.en)}</span>;
}
