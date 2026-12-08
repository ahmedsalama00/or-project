"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Card, { Btn, Th } from "@/components/Card";
import { ErrorState, LoadingSkeleton } from "@/components/States";
import SourceBadge from "@/components/SourceBadge";
import { PageHelp } from "@/components/Tour";
import { confirmSession, createRun, getPayload } from "@/lib/api/client";
import { n } from "@/lib/fmt";
import { TEMPLATE_META } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";

// Review & Confirm. GET /factories/{id}/payload is the exact optimizer input. Two exits:
//  - Guided / manual: POST /optimization-runs {confirmed:true, overrides}
//  - AI session (?session=): POST /assistant/confirm (freezes the payload) then POST /optimization-runs {confirmed_input_id}
function ReviewInner() {
  const { id } = useParams<{ id: string }>(); const r = useRouter(); const qc = useQueryClient(); const { lang } = useLang();
  const sp = useSearchParams(); const session = sp.get("session");
  const pv = useQuery({ queryKey: ["payload", id], queryFn: () => getPayload(id) });
  const [tpl, setTpl] = useState(sp.get("template") || "maximize_profit_v1");
  const [budget, setBudget] = useState<string>(); const [policy, setPolicy] = useState(sp.get("demand_policy") || TEMPLATE_META[sp.get("template") || "maximize_profit_v1"]?.policy || "shortage_allowed"); const [penalty, setPenalty] = useState("15");
  const [caps, setCaps] = useState<Record<string, string>>({}); const [ok, setOk] = useState<Record<string, boolean>>({}); const [name, setName] = useState(session ? "AI assistant run" : "Base"); const [baseline, setBaseline] = useState(true);
  useEffect(() => { if (pv.data && budget === undefined) setBudget(String(pv.data.payload?.budget ?? "")); }, [pv.data, budget]);
  const run = useMutation({
    mutationFn: async () => {
      const b = Number(budget);
      const ov = { budget: b, demand_policy: policy, shortage_penalty: Number(penalty), cost_convention: "conversion_only", horizon_label: "week", machine_capacity: Object.fromEntries(Object.entries(caps).filter(([, v]) => v !== "").map(([k, v]) => [k, Number(v)])) };
      if (baseline) await createRun(id, { scenario_name: `${name} (baseline)`, method: "baseline", template: tpl, overrides: ov });
      if (session) { const c = await confirmSession(session, { budget: b, demand_policy: policy }); return createRun(id, { scenario_name: name, method: "auto", template: tpl, confirmed_input_id: c.confirmed_input_id, overrides: ov }); }
      return createRun(id, { scenario_name: name, method: "auto", template: tpl, overrides: ov });
    },
    onSuccess: res => { qc.invalidateQueries({ queryKey: ["runs", id] }); qc.invalidateQueries({ queryKey: ["summary", id] }); r.push(`/f/${id}/runs/${res.run_id}`); },
  });
  if (pv.isLoading) return <LoadingSkeleton />;
  if (pv.isError) return <ErrorState error={pv.error} onRetry={() => pv.refetch()} />;
  const p = pv.data!.payload; const missing = pv.data!.missing_entities; const preview = pv.data!.model_preview;
  const inp = "w-28 rounded border p-1";
  const machines: { id: string; capacity_hours: number }[] = p.machines ?? []; const materials: { id: string; stock: number; purchase_limit: number }[] = p.materials ?? [];
  const rows: { k: string; label: string; value: React.ReactNode; unit: string; src: "user" | "file" | "assumption" }[] = [
    { k: "obj", label: tr(lang, "الهدف / نوع القرار", "Objective / decision type"), value: <select className="rounded border p-1" value={tpl} onChange={e => { setTpl(e.target.value); setPolicy(TEMPLATE_META[e.target.value].policy); }}>{Object.entries(TEMPLATE_META).map(([k, m]) => <option key={k} value={k}>{tr(lang, m.ar, m.en)}</option>)}</select>, unit: TEMPLATE_META[tpl]?.objective ?? "—", src: "user" },
    { k: "hor", label: tr(lang, "أفق التخطيط", "Planning horizon"), value: tr(lang, "أسبوع واحد (فترة واحدة، بدون جدولة داخل الأسبوع)", "1 week (single period — no sequencing inside the week)"), unit: "—", src: "assumption" },
    { k: "bud", label: tr(lang, "الميزانية", "Budget"), value: <input className={inp} value={budget ?? ""} onChange={e => setBudget(e.target.value)} />, unit: p.currency ?? "EGP", src: session ? "user" : "file" },
    ...machines.map(m => ({ k: `cap${m.id}`, label: `${tr(lang, "سعة", "Capacity")} ${m.id}`, value: <input className={inp} value={caps[m.id] ?? String(m.capacity_hours)} onChange={e => setCaps({ ...caps, [m.id]: e.target.value })} />, unit: tr(lang, "ساعة", "hours"), src: "file" as const })),
    { k: "stk", label: tr(lang, "مخزون الخامات", "Material stock"), value: materials.map(m => `${m.id}=${n(m.stock)}`).join(" · ") || "—", unit: tr(lang, "وحدة خامة", "material unit"), src: "file" },
    { k: "lim", label: tr(lang, "حدود الشراء", "Purchase limits"), value: materials.map(m => `${m.id}=${n(m.purchase_limit)}`).join(" · ") || "—", unit: tr(lang, "وحدة خامة", "material unit"), src: "file" },
    { k: "dem", label: tr(lang, "الطلب والأسعار", "Demand & prices"), value: `${(p.demand ?? []).length} ${tr(lang, "سطر منتج–منطقة", "product–region lines")}`, unit: "—", src: "file" },
    { k: "pol", label: tr(lang, "سياسة الطلب", "Demand policy"), value: <select className="rounded border p-1" value={policy} onChange={e => setPolicy(e.target.value)}><option value="shortage_allowed">shortage_allowed — {tr(lang, "يسمح بعجز", "unmet demand allowed")}</option><option value="must_fulfil">must_fulfil — {tr(lang, "لازم يتلبّى كله", "all demand must be met")}</option></select>, unit: "—", src: "user" },
    { k: "pen", label: tr(lang, "غرامة العجز", "Shortage penalty"), value: <input className={inp} value={penalty} onChange={e => setPenalty(e.target.value)} />, unit: `${p.currency ?? "EGP"}/unit`, src: "assumption" },
    { k: "cost", label: tr(lang, "اتفاقية التكلفة", "Cost convention"), value: tr(lang, "تكلفة المسار = تحويل فقط (الخامات تُحسب من BOM)", "route cost = conversion only (materials priced via BOM)"), unit: "—", src: "assumption" },
  ];
  const confirmed = rows.filter(x => ok[x.k]).length; const unconfirmedAssumptions = rows.filter(x => x.src === "assumption" && !ok[x.k]).length;
  const ready = confirmed === rows.length && missing.length === 0 && Number(budget) > 0;
  return <>
    <h1 className="text-2xl font-bold">{tr(lang, "المراجعة والتأكيد — قبل التحسين", "Review & Confirm — before optimization")}</h1>
    <PageHelp ar="دي آخر محطة قبل المحرك الرياضي. كل قيمة هتدخل للموديل معروضة بمصدرها: file = من جداول المصنع، user = اخترتها انت، assumption = افتراض لازم تراجعه. عدّل اللي عايزه (ميزانية، سعة ماكينة، سياسة الطلب)، علّم على كل صف، واضغط تأكيد. اختيارياً بيتشغّل معاها baseline (خوارزمية بسيطة) عشان تقارن."
      en="Last stop before the mathematical engine. Every value entering the model is listed with its source: file = factory tables, user = your choice, assumption = must be reviewed. Edit what you need (budget, machine capacity, demand policy), tick every row, press confirm. Optionally a baseline (simple greedy heuristic) runs too, for comparison." />
    {session && <div className="rounded-lg border border-cyan/60 bg-cyan/10 p-3 text-sm">{tr(lang, "جاي من المساعد الذكي: القيم اللي استخرجها هتتجمّد عند التأكيد، والمحرك بيحل بعدها.", "Coming from the AI assistant: the extracted values are frozen on confirm, then the engine solves.")} · session {session.slice(0, 8)}</div>}
    {missing.length > 0 && <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-700">{tr(lang, "بيانات ناقصة:", "Missing data:")} {missing.join(", ")} — <a className="underline" href={`/f/${id}/data/${missing[0]}`}>{tr(lang, "أكملها", "complete it")}</a></div>}
    <div className="grid gap-4 md:grid-cols-3">
      <Card className="md:col-span-2" title={tr(lang, "المعاملات (عدّل أي قيمة · أكّد الكل)", "Parameters (edit any value · confirm all)")}>
        <table className="w-full text-sm"><thead><tr>{[tr(lang, "الحقل", "Field"), tr(lang, "القيمة", "Value"), tr(lang, "الوحدة", "Unit"), tr(lang, "المصدر", "Source"), tr(lang, "تأكيد", "OK")].map(h => <Th key={h}>{h}</Th>)}</tr></thead>
          <tbody>{rows.map(x => <tr key={x.k} className="border-t"><td className="p-2">{x.label}</td><td>{x.value}</td><td>{x.unit}</td><td><SourceBadge source={x.src} /></td><td><input type="checkbox" checked={!!ok[x.k]} onChange={e => setOk({ ...ok, [x.k]: e.target.checked })} /></td></tr>)}</tbody></table>
        <div className="mt-2 flex gap-3 text-sm"><button className="text-cyanDark underline" onClick={() => setOk(Object.fromEntries(rows.filter(x => x.src !== "assumption").map(x => [x.k, true])))}>{tr(lang, "أكّد كل القيم الجاية من الملف", "Tick all file values")}</button>
          {unconfirmedAssumptions > 0 && <span className="font-semibold text-orange-600">{unconfirmedAssumptions} {tr(lang, "افتراض لازم تراجعه بنفسك", "assumption(s) — tick after checking")}</span>}</div>
      </Card>
      <Card title={tr(lang, "الموديل بالكلام", "Model preview (in words)")}>{preview ? <div className="space-y-3 text-sm">
        <div><b className="text-slate-500">{tr(lang, "يقرر", "Decide")}</b><ul className="list-disc ps-5">{preview.decide.map(d => <li key={d}>{d}</li>)}</ul></div>
        <div><b className="text-slate-500">{tr(lang, "الهدف", "Objective")}</b><br />{tpl === "maximize_profit_v1" ? preview.objective : tr(lang, TEMPLATE_META[tpl].descAr, TEMPLATE_META[tpl].descEn)}</div>
        <div><b className="text-slate-500">{tr(lang, "بشرط", "Subject to")}</b><ul className="list-disc ps-5">{preview.constraints.map(s => <li key={s}>{s}</li>)}</ul></div>
        <p className="text-xs text-slate-400">Template {preview.template} · OR-Tools MIP · time limit {p.time_limit_seconds} s</p></div> : <p className="text-sm text-slate-500">{tr(lang, "يظهر لما البيانات تكتمل.", "Shown once data is complete.")}</p>}</Card></div>
    <Card title={tr(lang, "جاهز للتحسين؟", "Ready to optimize?")}><p className="text-sm">{tr(lang, "مؤكَّد", "Confirmed")}: {confirmed} / {rows.length} · {tr(lang, "افتراضات غير مؤكدة", "Unconfirmed assumptions")}: {unconfirmedAssumptions}</p>
      <p className="my-2 text-xs text-slate-500">{tr(lang, "المساعد الذكي (لو استُخدم) استخرج قيم بس؛ ما حسبش أي حل. المحرك الحتمي بيحل بعد تأكيدك.", "The AI assistant (if used) extracted values only; it did not compute any solution. The deterministic engine solves after you confirm.")}</p>
      <div className="flex flex-wrap items-center gap-3"><input value={name} onChange={e => setName(e.target.value)} className="rounded border p-2 text-sm" placeholder="Scenario name" />
        <label className="text-sm"><input type="checkbox" checked={baseline} onChange={e => setBaseline(e.target.checked)} /> {tr(lang, "شغّل الـ baseline كمان (للمقارنة)", "Also run the baseline (greedy) for comparison")}</label>
        <Btn disabled={!ready || run.isPending} onClick={() => run.mutate()}>{run.isPending ? tr(lang, "جاري الحل…", "Solving…") : tr(lang, "تأكيد وتشغيل التحسين", "Confirm & run optimization")}</Btn></div>
      {!ready && <p className="mt-1 text-xs text-slate-500">{tr(lang, "الزرار بيتفعّل لما كل الصفوف تتأكد والبيانات تكتمل والميزانية أكبر من صفر.", "Enabled when all rows are confirmed, data is complete and budget > 0.")}</p>}
      {run.isError && <div className="mt-2"><ErrorState error={run.error} /></div>}</Card>
  </>;
}

export default function Review() {
  return <Suspense fallback={<LoadingSkeleton />}><ReviewInner /></Suspense>;
}
