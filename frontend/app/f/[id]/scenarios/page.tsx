"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Card, { Btn, Th } from "@/components/Card";
import StatusBadge from "@/components/StatusBadge";
import { ErrorState, Q } from "@/components/States";
import { PageHelp } from "@/components/Tour";
import { compareRuns, createRun, getData, listRuns } from "@/lib/api/client";
import { n } from "@/lib/fmt";
import { useLang, tr } from "@/lib/i18n";

const METRICS: [string, string, string][] = [["profit", "الربح", "Profit"], ["revenue", "الإيراد", "Revenue"], ["total_cost", "إجمالي التكلفة", "Total cost"], ["demand_fulfilled_pct", "تلبية الطلب %", "Demand fulfilled %"], ["avg_utilization_pct", "متوسط الاستغلال %", "Avg utilization %"], ["budget_used_pct", "الميزانية المستخدمة %", "Budget used %"]];

export default function Scenarios() {
  const { id } = useParams<{ id: string }>(); const { lang } = useLang(); const qc = useQueryClient();
  const runs = useQuery({ queryKey: ["runs", id], queryFn: () => listRuns(id) });
  const machines = useQuery({ queryKey: ["data", id, "machines"], queryFn: () => getData(id, "machines") });
  const [sel, setSel] = useState<string[]>([]);
  useEffect(() => { if (runs.data && sel.length === 0) setSel(runs.data.filter(r => r.status === "DONE").slice(0, 2).map(r => r.run_id)); }, [runs.data, sel.length]);
  const cmp = useQuery({ enabled: sel.length >= 2, queryKey: ["compare", ...sel], queryFn: () => compareRuns(sel) });
  const [f, setF] = useState({ budget: "", machine: "", hours: "", policy: "shortage_allowed", name: "", method: "auto" as "auto" | "baseline" });
  const wi = useMutation({
    mutationFn: () => createRun(id, { scenario_name: f.name || "What-if", method: f.method, overrides: { ...(f.budget ? { budget: Number(f.budget) } : {}), demand_policy: f.policy, ...(f.machine && f.hours !== "" ? { machine_capacity: { [f.machine]: Number(f.hours) } } : {}) } }),
    onSuccess: r => { qc.invalidateQueries({ queryKey: ["runs", id] }); qc.invalidateQueries({ queryKey: ["summary", id] }); setSel(s => [...s, r.run_id]); },
  });
  const toggle = (rid: string) => setSel(s => (s.includes(rid) ? s.filter(x => x !== rid) : [...s, rid]));
  const inp = "w-full rounded-lg border p-2"; const m = cmp.data?.metrics ?? [];
  return <>
    <h1 className="text-2xl font-bold">{tr(lang, "السيناريوهات والمقارنة", "Scenario Comparison")}</h1>
    <PageHelp ar="هنا بتقارن تشغيلين أو أكتر جنب بعض (الفروق محسوبة في الـ Backend بالنسبة لأول تشغيل)، وبتعمل سيناريوهات what-if من بيانات المصنع الحالية: ميزانية مختلفة، ماكينة واقفة (سعة 0)، أو سياسة طلب تانية. المقارنة العادلة للتقرير: baseline ضد auto على نفس البيانات."
      en="Compare two or more runs side by side (deltas are computed by the backend relative to the first run) and create what-if scenarios from the current factory data: a different budget, a machine down (capacity 0), or another demand policy. The fair comparison for the report: baseline vs auto on the same data." />
    <p className="text-sm">{tr(lang, "اختر تشغيلين أو أكثر بنفس القالب.", "Select 2 or more saved runs with the same template.")}</p>
    <Q q={runs} empty={d => d.length === 0}>{d => <div className="grid gap-2 md:grid-cols-3">{d.filter(r => r.status === "DONE").map(r => <label key={r.run_id} className={`flex items-center gap-2 rounded-lg border p-3 text-sm font-semibold ${sel.includes(r.run_id) ? "border-cyanDark bg-cyan/10" : "bg-white"}`}><input type="checkbox" checked={sel.includes(r.run_id)} onChange={() => toggle(r.run_id)} />{r.label} <span className="text-xs font-normal text-slate-500">({r.method})</span> {r.solver_status && <StatusBadge status={r.solver_status} />}<Link className="ms-auto text-xs text-cyanDark" href={`/f/${id}/runs/${r.run_id}`}>open</Link></label>)}</div>}</Q>
    {sel.length < 2 ? <p className="text-orange-600">{tr(lang, "اختر تشغيلين على الأقل.", "Pick at least 2 runs.")}</p> : cmp.isLoading ? <p>…</p> : cmp.isError ? <ErrorState error={cmp.error} onRetry={() => cmp.refetch()} /> : cmp.data && <>
      <div className="grid gap-4 md:grid-cols-2">
        <Card title={tr(lang, "المقاييس (نفس التعريفات لكل التشغيلات)", "Metrics (same definitions for all runs)")}><div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><Th>{tr(lang, "المقياس", "Metric")}</Th>{m.map((x, i) => <Th key={x.run_id}>{x.label}{i > 0 ? " (Δ vs 1st)" : ""}</Th>)}</tr></thead>
          <tbody><tr className="border-t"><td className="p-2">{tr(lang, "الحالة", "Status")}</td>{m.map(x => <td key={x.run_id}>{x.solver_status ? <StatusBadge status={x.solver_status} /> : "—"}</td>)}</tr>
            <tr className="border-t"><td className="p-2">{tr(lang, "الطريقة", "Method")}</td>{m.map(x => <td key={x.run_id}>{x.method}</td>)}</tr>
            {METRICS.map(([k, a, e]) => <tr key={k} className="border-t"><td className="p-2">{tr(lang, a, e)}</td>{m.map((x, i) => { const dv = i > 0 ? (cmp.data!.deltas.find(d => d.run_id === x.run_id)?.[k] as number | null) : null; return <td key={x.run_id}>{n((x as unknown as Record<string, number | null>)[k])}{i > 0 && dv != null && <span className={`ms-1 text-xs ${dv >= 0 ? "text-green-700" : "text-red-600"}`}>({dv >= 0 ? "+" : ""}{n(dv)})</span>}</td>; })}</tr>)}</tbody></table></div></Card>
        <Card title={tr(lang, "الربح / التكلفة لكل تشغيل", "Profit / cost by run")}><div className="h-64" dir="ltr"><ResponsiveContainer><BarChart data={m}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="label" /><YAxis /><Tooltip /><Legend /><Bar dataKey="profit" name="profit" fill="#0077B6" /><Bar dataKey="total_cost" name="total cost" fill="#0B1F3A" /></BarChart></ResponsiveContainer></div></Card></div>
      {cmp.data.warnings.map(w => <div key={w} className="rounded-lg border border-orange-400 bg-orange-50 p-3 text-sm font-semibold text-orange-700">{w}</div>)}</>}
    <Card title={tr(lang, "What-if: سيناريو جديد من بيانات المصنع الحالية", "What-if: new scenario from the current factory data")}><div className="grid gap-3 md:grid-cols-6">
      <label className="text-sm font-semibold">{tr(lang, "اسم السيناريو", "Scenario name")}<input className={inp} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} placeholder="Budget +20%" /></label>
      <label className="text-sm font-semibold">{tr(lang, "الميزانية", "Budget")}<input className={inp} value={f.budget} onChange={e => setF({ ...f, budget: e.target.value })} placeholder={tr(lang, "من البيانات", "from data")} /></label>
      <label className="text-sm font-semibold">{tr(lang, "ماكينة", "Machine")}<select className={inp} value={f.machine} onChange={e => setF({ ...f, machine: e.target.value })}><option value="">—</option>{machines.data?.map(x => <option key={String(x.code)}>{String(x.code)}</option>)}</select></label>
      <label className="text-sm font-semibold">{tr(lang, "سعتها (ساعات)", "Its capacity (hours)")}<input className={inp} value={f.hours} onChange={e => setF({ ...f, hours: e.target.value })} placeholder="0 = down" /></label>
      <label className="text-sm font-semibold">{tr(lang, "سياسة الطلب", "Demand policy")}<select className={inp} value={f.policy} onChange={e => setF({ ...f, policy: e.target.value })}><option>shortage_allowed</option><option>must_fulfil</option></select></label>
      <label className="text-sm font-semibold">{tr(lang, "الطريقة", "Method")}<select className={inp} value={f.method} onChange={e => setF({ ...f, method: e.target.value as "auto" | "baseline" })}><option value="auto">auto (OR-Tools)</option><option value="baseline">baseline (greedy)</option></select></label></div>
      <div className="mt-3 flex items-center gap-3"><Btn disabled={wi.isPending} onClick={() => wi.mutate()}>{wi.isPending ? "…" : tr(lang, "شغّل السيناريو", "Run scenario")}</Btn><span className="text-xs text-slate-500">{tr(lang, "السيناريو بيتسجّل كتشغيل جديد ويتضاف للمقارنة تلقائياً.", "The scenario is saved as a new run and added to the comparison automatically.")}</span></div>{wi.isError && <div className="mt-2"><ErrorState error={wi.error} /></div>}</Card>
  </>;
}
