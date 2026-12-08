"use client";
// "Your business model" — how this industry is mapped onto the optimizer, its real planning problems, the limits the
// engine enforces and the decisions it can take, all in the owner's vocabulary. Content comes from GET /industries/{id}.
import { useState } from "react";
import Card from "@/components/Card";
import Icon, { INDUSTRY_ICON } from "@/components/Icon";
import type { IndustryProfile } from "@/lib/api/types";
import { TEMPLATE_META } from "@/lib/api/types";
import { bi } from "@/lib/useIndustry";
import { useLang, tr } from "@/lib/i18n";

export { INDUSTRY_ICON };

export default function IndustryPanel({ p, compact }: { p: IndustryProfile; compact?: boolean }) {
  const { lang } = useLang(); const [tab, setTab] = useState<"model" | "problems" | "limits" | "decisions">("problems");
  const tabs: [typeof tab, string, string][] = [["problems", "مشاكل حقيقية بنحلها", "Real problems we solve"], ["model", "إزاي بنمثّل مصنعك", "How we model your plant"], ["limits", "القيود اللي المحرك بيحترمها", "Limits the engine enforces"], ["decisions", "القرارات المتاحة", "Decisions available"]];
  return (
    <Card className="border-s-4 border-navy">
      <div className="flex flex-wrap items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-navy text-white"><Icon name={INDUSTRY_ICON[p.id] ?? "factory"} size={20} /></span>
        <div className="min-w-0 flex-1"><h2 className="font-bold">{bi(lang, p.name)} — {tr(lang, "مساحة عمل جاهزة", "ready workspace")}</h2>
          <p className="text-sm text-slate-600">{bi(lang, p.tagline)}</p>
          {!compact && <p className="mt-2 text-sm leading-relaxed">{bi(lang, p.description)}</p>}</div>
      </div>
      <div className="mt-3 flex flex-wrap gap-1">{tabs.map(([k, a, e]) => <button key={k} onClick={() => setTab(k)} className={`rounded-full px-3 py-1 text-xs font-semibold ${tab === k ? "bg-navy text-white" : "bg-slate-100"}`}>{tr(lang, a, e)}</button>)}</div>
      <div className="mt-3 text-sm">
        {tab === "problems" && <ul className="grid gap-2 md:grid-cols-2">{p.real_problems.map((x, i) => <li key={i} className="flex gap-2 rounded-lg bg-cyan/10 p-2"><Icon name="question" className="mt-0.5 shrink-0 text-cyanDark" />{bi(lang, x)}</li>)}</ul>}
        {tab === "model" && <ol className="list-decimal space-y-1 ps-5">{p.how_we_model.map((x, i) => <li key={i}>{bi(lang, x)}</li>)}</ol>}
        {tab === "limits" && <ul className="space-y-1">{p.constraints.map(c => <li key={c.name} className="flex gap-2"><code className="rounded bg-slate-100 px-1 text-xs">{c.name}</code><span>{lang === "ar" ? c.ar : c.en}</span></li>)}</ul>}
        {tab === "decisions" && <ol className="space-y-2">{p.objectives.map((o, i) => <li key={o.template} className="rounded-lg border p-2"><b>{i + 1}. {bi(lang, o.title)}</b> <span className="text-xs text-slate-500">({tr(lang, TEMPLATE_META[o.template]?.ar ?? o.template, TEMPLATE_META[o.template]?.en ?? o.template)})</span><p className="text-slate-600">{bi(lang, o.why)}</p></li>)}</ol>}
      </div>
      <p className="mt-3 text-xs text-slate-400">{tr(lang, "النموذج الرياضي واحد لكل الصناعات؛ مساحة العمل بتغيّر المصطلحات والأسئلة والاقتراحات والمثال فقط. مفيش رقم بيتفترض عنك.", "The mathematical model is the same for every industry; the workspace changes vocabulary, questions, suggestions and the example only. No number is ever assumed for you.")}</p>
    </Card>
  );
}
