"use client";
import Icon from "@/components/Icon";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Card, { Btn, Th } from "@/components/Card";
import StatusBadge from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingSkeleton } from "@/components/States";
import { PageHelp } from "@/components/Tour";
import { exportRun, getRun } from "@/lib/api/client";
import { n } from "@/lib/fmt";
import { OBJECTIVE_LABEL, TEMPLATE_META } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";

function Tbl({ head, rows }: { head: string[]; rows: (string | number | React.ReactNode)[][] }) {
  if (!rows.length) return <EmptyState message="—" />;
  return <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{head.map(h => <Th key={h}>{h}</Th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i} className="border-t">{r.map((c, j) => <td key={j} className="p-2">{c}</td>)}</tr>)}</tbody></table></div>;
}

export default function RunPage() {
  const { id, runId } = useParams<{ id: string; runId: string }>(); const { lang } = useLang();
  const q = useQuery({ queryKey: ["run", runId], queryFn: () => getRun(runId), refetchInterval: s => (s.state.data?.status === "RUNNING" ? 2000 : false) });
  if (q.isLoading) return <LoadingSkeleton />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const run = q.data!; const r = run.result; const cur = (run.input?.currency as string) ?? "";
  if (run.status === "RUNNING") return <p>{tr(lang, "جاري الحل…", "Solving…")}</p>;
  if (!r) return <ErrorState error={new Error("No result stored for this run")} />;
  const f = r.financials; const checks = r.constraint_checks ?? []; const binding = new Set(r.binding_constraints ?? []);
  const cost = f ? [["Production", f.production_cost, "bg-navy"], ["Materials", f.material_purchase_cost, "bg-cyanDark"], ["Resources", f.resource_cost ?? 0, "bg-slate-500"], ["Transport", f.transport_cost, "bg-cyan"], ["Penalty", f.shortage_penalty, "bg-orange-500"]] as const : [];
  const total = cost.reduce((a, c) => a + c[1], 0);
  const products: string[] = (run.input?.products as { id: string }[] | undefined)?.map(p => p.id) ?? []; const machines: string[] = (run.input?.machines as { id: string }[] | undefined)?.map(m => m.id) ?? [];
  const plan = (p: string, m: string) => r.production_plan?.find(l => l.product === p && l.machine === m)?.quantity ?? 0;
  return <>
    <div className="flex flex-wrap items-center gap-3">
      <h1 className="text-2xl font-bold">{tr(lang, "نتائج التحسين", "Optimization Results")} — {run.scenario_name || run.run_id.slice(0, 8)}</h1>
      <StatusBadge status={r.status} />
      <span className="ms-auto flex gap-2"><Btn className="inline-flex items-center gap-1.5 border bg-white" onClick={() => exportRun(run.run_id)}><Icon name="download" />{tr(lang, "تصدير CSV", "Export CSV")}</Btn><Link href={`/f/${id}/scenarios`} className="rounded-lg bg-cyanDark px-4 py-2 text-sm font-semibold text-white">{tr(lang, "قارن", "Compare")}</Link></span>
    </div>
    <PageHelp ar="دي الخطة اللي المحرك الرياضي اقترحها على البيانات اللي أكدتها. الحالة: OPTIMAL = أفضل خطة مثبتة، FEASIBLE = خطة صالحة من غير إثبات أمثلية، INFEASIBLE = مفيش خطة تحقق كل القيود (هتلاقي السبب تحت). «فحص القيود» جدول مستقل بيتحقق إن الخطة فعلاً ما كسرتش أي قيد، و«binding» معناه القيد ده هو اللي بيحدّ الربح."
      en="This is the plan the mathematical engine proposed for the data you confirmed. Status: OPTIMAL = best plan proven, FEASIBLE = valid plan without optimality proof, INFEASIBLE = no plan satisfies all constraints (the reason is shown below). “Constraint checks” is an independent verification that no constraint is violated; “binding” marks the constraints that limit profit." />
    <p className="text-sm text-slate-600">{tr(lang, "وقت الحل", "Solved in")} {n((r.solve_time_ms ?? 0) / 1000)} s · {r.solver_backend ?? r.method} · model v{r.model_version ?? run.model_version} · {tr(lang, "المصدر", "source")}: {run.input_source ?? "—"} · run {run.run_id.slice(0, 8)}{checks.length ? ` · ${checks.filter(c => c.ok).length}/${checks.length} ${tr(lang, "قيد ناجح", "constraint checks passed")}` : ""}</p>
    {r.method === "heuristic_fallback" && <p className="flex items-start gap-2 rounded border border-orange-300 bg-orange-50 p-2 text-sm text-orange-800"><Icon name="alert" className="mt-0.5" />{tr(lang, "OR-Tools مش متثبت على السيرفر — النتيجة من خوارزمية تقريبية (غير مثبتة الأمثلية). ثبّت ortools في الـ backend.", "OR-Tools is not installed on the server — this result comes from a heuristic (optimality not proven). Install ortools in the backend.")}</p>}
    {r.error && <ErrorState error={new Error(r.error)} />}
    {r.warnings?.map(w => <p key={w} className="flex items-start gap-2 rounded border border-orange-300 bg-orange-50 p-2 text-sm text-orange-800"><Icon name="alert" className="mt-0.5" />{w}</p>)}
    {r.status === "INFEASIBLE" && <Card title={tr(lang, "ليه مفيش خطة ممكنة؟", "Why is there no feasible plan?")} className="border-red-300">
      <ul className="list-disc ps-5 text-sm">{(r.diagnostics?.summary ?? []).map(s => <li key={s}>{s}</li>)}</ul>
      {r.diagnostics?.hint && <p className="mt-2 flex items-start gap-2 text-sm text-slate-600"><Icon name="bulb" className="mt-0.5 text-cyanDark" />{r.diagnostics.hint}</p>}
      <p className="mt-2 text-xs text-slate-500">{tr(lang, "جرّب: سياسة shortage_allowed، زوّد سعة ماكينة أو الميزانية، أو قلّل الطلب في «السيناريوهات».", "Try: demand policy shortage_allowed, more machine capacity or budget, or lower demand — in Scenarios.")}</p></Card>}
    {f && r.status !== "INFEASIBLE" && <>
      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-navy p-4 text-white">
        <div><div className="text-xs text-cyan">{tr(lang, "نوع القرار", "Decision")}: {tr(lang, TEMPLATE_META[run.template]?.ar ?? run.template, TEMPLATE_META[run.template]?.en ?? run.template)}</div>
          <div className="text-2xl font-bold">{tr(lang, ...(OBJECTIVE_LABEL[r.objective_label ?? "profit"] ?? ["الهدف", "Objective"]))} ({r.objective_sense === "min" ? tr(lang, "أقل ما يمكن", "minimized") : tr(lang, "أعلى ما يمكن", "maximized")}): {n(r.objective_value)} {r.objective_label === "units_delivered" ? tr(lang, "وحدة", "units") : cur}</div></div>
        {run.template === "meet_demand_v1" && <div className="ms-auto rounded-lg bg-green-600 px-3 py-2 text-sm font-semibold">{tr(lang, "نعم — كل الطلب يمكن تغطيته بالميزانية", "Yes — all demand can be met within the budget")}</div>}
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">{([[tr(lang, "الإيراد", "Revenue"), f.revenue], [tr(lang, "إجمالي التكلفة", "Total cost"), f.production_cost + f.material_purchase_cost + (f.resource_cost ?? 0) + f.transport_cost + f.shortage_penalty], [tr(lang, "الربح", "Profit"), f.profit], [tr(lang, "الميزانية المستخدمة %", "Budget used %"), f.budget_used_pct]] as const).map(([l, v]) => <Card key={l}><div className="text-sm text-slate-500">{l}</div><div className="text-2xl font-bold">{n(v)} {l.includes("%") ? "" : cur}</div></Card>)}</div></>}
    {r.status === "INFEASIBLE" && run.template === "meet_demand_v1" && <div className="rounded-xl bg-red-600 p-4 text-white"><div className="text-xs">{tr(lang, "نوع القرار: تغطية كل الطلب بالميزانية؟", "Decision: meet all demand within budget?")}</div><div className="text-2xl font-bold">{tr(lang, "لا — لا يمكن تغطية كل الطلب بالقيود الحالية. الأسباب بالأسفل.", "No — all demand cannot be met under the current limits. Reasons below.")}</div></div>}
    {r.status !== "INFEASIBLE" && <div className="grid gap-4 md:grid-cols-2">
      <Card title={tr(lang, "خطة الإنتاج (وحدات) — منتج × ماكينة", "Production plan (units) — product × machine")}>
        {products.length && machines.length ? <Tbl head={[tr(lang, "منتج", "Product"), ...machines, tr(lang, "الإجمالي", "Total")]} rows={products.map(p => [p, ...machines.map(m => n(plan(p, m))), <b key="t">{n(machines.reduce((a, m) => a + plan(p, m), 0))}</b>])} />
          : <Tbl head={["Product", "Machine", "Qty"]} rows={(r.production_plan ?? []).map(p => [p.product, p.machine, n(p.quantity)])} />}
        <h3 className="mb-1 mt-4 text-sm font-semibold">{tr(lang, "استغلال الماكينات %", "Machine utilization %")}</h3><div className="h-56" dir="ltr"><ResponsiveContainer><BarChart data={r.utilization ?? []}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="machine" /><YAxis domain={[0, 100]} /><Tooltip /><Bar dataKey="pct" fill="#00B4D8" /></BarChart></ResponsiveContainer></div></Card>
      <Card title={tr(lang, "الخامات والمشتريات", "Materials & procurement")}><Tbl head={[tr(lang, "خامة", "Material"), tr(lang, "المطلوب", "Needed"), tr(lang, "من المخزون", "From stock"), tr(lang, "شراء", "Purchased"), tr(lang, "حد المورد", "Limit")]} rows={(r.material_usage ?? []).map(m => [m.material, n(m.consumed), n(m.from_stock), n(m.purchased), n(m.purchase_limit)])} />
        <h3 className="mb-1 mt-4 text-sm font-semibold">{tr(lang, "توزيع التكلفة", "Cost breakdown")}</h3><div className="flex h-8 overflow-hidden rounded bg-slate-200" dir="ltr">{total > 0 && cost.map(c => <div key={c[0]} className={c[2]} style={{ width: `${(c[1] / total) * 100}%` }} />)}</div>
        <div className="mt-1 flex flex-wrap gap-3 text-xs">{cost.map(c => <span key={c[0]}><i className={`me-1 inline-block h-2 w-2 ${c[2]}`} />{c[0]}: {n(c[1])}</span>)}</div></Card>
      {!!r.resource_use?.length && <Card title={tr(lang, "الموارد المشتركة (عمالة / طاقة / صهر / خزانات)", "Shared resources (labour / energy / melt shop / tanks)")}>
        <Tbl head={[tr(lang, "المورد", "Resource"), tr(lang, "المستخدم", "Used"), tr(lang, "المتاح", "Available"), "%", tr(lang, "التكلفة", "Cost")]} rows={r.resource_use.map(u => [u.resource, `${n(u.used)} ${u.unit}`, `${n(u.capacity)} ${u.unit}`, <span key="p" className={u.pct >= 99.5 ? "font-bold text-orange-700" : ""}>{n(u.pct)}%</span>, n(u.cost)])} />
        <p className="mt-2 text-xs text-slate-500">{tr(lang, "100% = المورد ده هو اللي بيحدّ الخطة (مثلاً ورشة الصهر أو خزانات التعتيق).", "100% = this resource is what limits the plan (e.g. the melt shop or the maceration tanks).")}</p></Card>}
      <Card title={tr(lang, "الشحن حسب المنطقة (وحدات)", "Shipments by region (units)")}><Tbl head={[tr(lang, "منتج", "Product"), tr(lang, "منطقة", "Region"), tr(lang, "مشحون", "Shipped"), tr(lang, "الطلب", "Demand"), tr(lang, "عجز", "Unmet")]} rows={(r.shipments ?? []).map(s => [s.product, s.region, n(s.quantity), n(s.demand), <span key="u" className={s.unmet > 0 ? "font-bold text-orange-700" : ""}>{n(s.unmet)}</span>])} /></Card>
      <Card title={tr(lang, "فحص القيود (مدقّق مستقل)", "Constraint checks (independent validator)")}><Tbl head={[tr(lang, "القيد", "Constraint"), "LHS", "op", "RHS", "Slack", "OK"]} rows={checks.map(c => [<span key="n" className={binding.has(c.name) ? "font-bold" : ""}>{c.name}{binding.has(c.name) ? " (binding)" : ""}</span>, n(c.lhs), c.op, n(c.rhs), n(c.slack), c.ok ? <Icon key="ok" name="check" className="text-green-600" /> : <Icon key="x" name="x" className="text-red-600" />])} />
        <p className="mt-2 text-xs text-slate-500">{tr(lang, "القيود المقيِّدة (slack = 0) هي اللي بتحدّ الربح:", "Binding constraints (slack = 0) are what limits profit:")} {[...binding].join(", ") || "—"}</p></Card>
    </div>}
  </>;
}
