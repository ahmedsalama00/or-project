"use client";
import Icon from "@/components/Icon";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import Card, { Btn } from "@/components/Card";
import { PageHelp } from "@/components/Tour";
import { getSummary } from "@/lib/api/client";
import { REQUIRED_ENTITIES, TEMPLATE_META } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";
import { bi, useIndustry } from "@/lib/useIndustry";

const INPUTS: [string, string, string[]][] = [["المنتجات", "Products", ["products"]], ["الماكينات والسعة (ساعات)", "Machines & capacity (hours)", ["machines"]], ["مسارات التصنيع (وقت، تكلفة)", "Routes (time, cost)", ["routes"]], ["الخامات", "Raw materials", ["materials"]], ["المكونات BOM", "BOM", ["bom"]], ["الطلب والأسعار", "Demand & prices", ["demand"]], ["مناطق البيع / النقل", "Regions / transport", ["regions"]], ["الميزانية", "Budget", ["budget"]], ["الموارد المشتركة (اختياري)", "Shared resources (optional)", ["resources"]]];

export default function Guided() {
  const { id } = useParams<{ id: string }>(); const { lang } = useLang(); const r = useRouter();
  const [step, setStep] = useState(1); const [tpl, setTpl] = useState("maximize_profit_v1");
  const { profile } = useIndustry(id);
  const order = profile ? profile.objectives.map(o => o.template) : Object.keys(TEMPLATE_META);
  const why = (k: string) => profile?.objectives.find(o => o.template === k);
  const sum = useQuery({ queryKey: ["summary", id], queryFn: () => getSummary(id) });
  const has = (e: string) => (sum.data?.entity_counts?.[e] ?? 0) > 0;
  const missing = (sum.data?.missing_entities ?? []).filter(e => REQUIRED_ENTITIES.includes(e));
  const meta = TEMPLATE_META[tpl];
  return <>
    <h1 className="text-2xl font-bold">{tr(lang, "الإعداد الموجَّه", "Guided Decision Setup")}</h1>
    <PageHelp ar="اختار نوع القرار (أربعة أنواع، كلها شغالة في المحرك)، اتأكد إن الجداول المطلوبة موجودة، وكمّل للمراجعة. لو مفيش بيانات، أسهل طريق هو تبويب «ابني مصنعي» في المساعد الذكي." en="Pick the decision type (four types, all implemented in the engine), check that the required tables exist, then continue to Review. If you have no data yet, the fastest path is the “Build my factory” tab in the AI assistant." />
    <div className="grid grid-cols-3 gap-2">{[["نوع القرار", "Decision type"], ["المدخلات المطلوبة", "Required inputs"], ["ملخص", "Summary"]].map(([a, e], i) => <div key={e} className={`rounded-lg p-2 text-center text-sm font-semibold ${step === i + 1 ? "bg-navy text-white" : "bg-white"}`}>{i + 1} {tr(lang, a, e)}</div>)}</div>
    {step === 1 && <><h2 className="text-lg font-bold">{tr(lang, "عايز تقرر إيه الفترة دي؟", "What do you want to decide this period?")}</h2>
      {profile && <p className="text-sm text-slate-600">{tr(lang, `مرتّبة حسب أهميتها لـ${bi(lang, profile.name)}:`, `Ranked by how often a ${bi(lang, profile.name).toLowerCase()} needs them:`)}</p>}
      <div className="grid gap-4 md:grid-cols-2">{order.map((k, i) => { const m = TEMPLATE_META[k]; const o = why(k); return <button key={k} onClick={() => setTpl(k)} className={`rounded-xl border p-4 text-start ${tpl === k ? "border-cyanDark bg-cyan/10" : "bg-white"}`}><b className="inline-flex items-center gap-2"><Icon name={tpl === k ? "dot" : "dotOutline"} className={tpl === k ? "text-cyanDark" : "text-slate-400"} />{profile ? `${i + 1}. ` : ""}{o ? bi(lang, o.title) : tr(lang, m.ar, m.en)}</b>{o && <span className="ms-2 text-xs text-slate-500">({tr(lang, m.ar, m.en)})</span>}<p className="text-sm">{o ? bi(lang, o.why) : tr(lang, m.descAr, m.descEn)}</p><p className="mt-2 text-xs text-slate-400">template: {k} · objective: {m.objective} · default policy: {m.policy}</p></button>; })}</div></>}
    {step >= 2 && <Card title={`${tr(lang, "المدخلات المطلوبة لـ", "Required inputs for")} “${tr(lang, meta.ar, meta.en)}”`}><div className="grid gap-2 md:grid-cols-4">
      {INPUTS.map(([a, e, es]) => { const ok = es.every(has); const opt = es[0] === "resources"; const lbl = profile?.entities?.[es[0]]; return <div key={e} className="rounded-lg bg-slate-100 p-2 text-sm"><Icon name="dot" size={12} className={ok ? "text-green-600" : opt ? "text-slate-400" : "text-red-500"} /> <b>{lbl ? bi(lang, lbl.label) : tr(lang, a, e)}</b><div className="text-xs text-slate-500">{ok ? tr(lang, "موجود", "present") : opt ? tr(lang, "اختياري", "optional") : tr(lang, "ناقص", "missing")}</div>{lbl && <div className="mt-1 text-[11px] text-slate-500">{bi(lang, lbl.why)}</div>}</div>; })}</div>
      {missing.length > 0 && <p className="mt-3 text-sm text-orange-700">{tr(lang, "ناقص:", "Missing:")} {missing.join(", ")} — <Link className="underline" href={`/f/${id}/assistant`}>{tr(lang, "ابنيها بالمساعد", "build with the assistant")}</Link> / <Link className="underline" href={`/f/${id}/data/${missing[0]}`}>{tr(lang, "بيانات المصنع", "Factory Data")}</Link> / <Link className="underline" href={`/f/${id}/import`}>{tr(lang, "استيراد", "Import")}</Link></p>}</Card>}
    {step === 3 && <Card title={tr(lang, "ملخص", "Summary")}><p>{tr(lang, meta.ar, meta.en)} · {tpl} · {tr(lang, "سياسة الطلب الافتراضية", "default demand policy")}: {meta.policy}</p>
      {missing.length ? <p className="mt-2 text-sm text-red-600">{tr(lang, "كمّل البيانات الناقصة الأول.", "Complete the missing data first.")}</p>
        : <Btn className="mt-2" onClick={() => r.push(`/f/${id}/review?template=${tpl}&demand_policy=${meta.policy}&name=${encodeURIComponent(tr(lang, meta.ar, meta.en))}`)}>{tr(lang, "اذهب للمراجعة والتأكيد", "Go to Review & Confirm")} <Icon name="arrow" /></Btn>}</Card>}
    <div className="flex justify-between"><Btn className="inline-flex items-center gap-1.5 border bg-white" disabled={step === 1} onClick={() => setStep(s => s - 1)}><Icon name="arrowBack" />{tr(lang, "رجوع", "Back")}</Btn>{step < 3 && <Btn className="inline-flex items-center gap-1.5 bg-cyanDark text-white" onClick={() => setStep(s => s + 1)}>{tr(lang, "التالي", "Next")}<Icon name="arrow" /></Btn>}</div>
  </>;
}
