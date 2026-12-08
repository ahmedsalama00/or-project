"use client";
// Landing = choose an industry workspace. Perfume and Steel are ready (profile + vocabulary + example data);
// "Custom" is shown but disabled for now. Existing workspaces are listed with their industry badge.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Btn } from "@/components/Card";
import Icon, { INDUSTRY_ICON } from "@/components/Icon";
import LangToggle from "@/components/LangToggle";
import { ErrorState, Q } from "@/components/States";
import { createFactory, health, listFactories, listIndustries } from "@/lib/api/client";
import type { IndustryCard } from "@/lib/api/types";
import { bi } from "@/lib/useIndustry";
import { useLang, tr } from "@/lib/i18n";

export default function Workspaces() {
  const { lang } = useLang(); const r = useRouter(); const qc = useQueryClient();
  const inds = useQuery({ queryKey: ["industries"], queryFn: listIndustries });
  const facs = useQuery({ queryKey: ["factories"], queryFn: listFactories });
  const h = useQuery({ queryKey: ["health"], queryFn: health, retry: false });
  const [pick, setPick] = useState<IndustryCard | null>(null); const [name, setName] = useState("");
  const create = useMutation({ mutationFn: () => createFactory(name.trim() || `${bi(lang, pick!.name)}`, pick?.currency ?? "EGP", pick!.id),
    onSuccess: f => { qc.invalidateQueries({ queryKey: ["factories"] }); r.push(`/f/${f.factory_id}`); } });
  const steps = [["اختار صناعتك: عطور أو حديد وصلب. مساحة العمل عارفة مصطلحات البيزنس وقيوده وأهدافه.", "Pick your industry: perfume or steel. The workspace knows the vocabulary, limits and goals of that business."],
    ["احكي عن مصنعك للمساعد بلغتك — أو استورد Excel/CSV — أو حمّل المثال الجاهز للصناعة.", "Describe your plant to the assistant in your own words — or import Excel/CSV — or load the industry example."],
    ["راجع الجداول اللي اتبنت من كلامك، عدّل أي رقم، أكّد.", "Review the tables built from your words, edit any number, confirm."],
    ["المحرك الرياضي يطلّع الخطة: كميات، مشتريات، شحن، ربح، القيد اللي بيحدّك، وليه.", "The engine returns the plan: quantities, purchases, shipments, profit, the limit that binds you, and why."]];
  return (
    <div className="grid min-h-screen md:grid-cols-5">
      <div className="bg-navy2 p-10 text-white md:col-span-2">
        <div className="mb-8"><LangToggle /></div>
        <h1 className="text-3xl font-bold">Industrial Planning &amp; Optimization System</h1>
        <p className="mt-4 text-slate-300">{tr(lang, "مساحات عمل جاهزة لكل صناعة: بتفهم البيزنس، بتسأل بس عن اللي الصناعة دي فعلاً محتاجاه، وبتحل مشكلة التخطيط الأسبوعي الحقيقية بمحرك رياضي.", "Industry-ready workspaces: they understand the business, ask only for what that industry really needs, and solve the real weekly planning problem with a mathematical engine.")}</p>
        <h2 className="mt-8 font-semibold text-cyan">{tr(lang, "إزاي بيشتغل", "How it works")}</h2>
        <ol className="mt-3 space-y-2 text-sm">{steps.map(([a, e], i) => <li key={i} className="flex gap-3"><span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-cyanDark text-xs font-bold">{i + 1}</span><span>{tr(lang, a, e)}</span></li>)}</ol>
        {h.isError && <div className="mt-8 flex items-start gap-2 rounded-lg bg-white/5 p-3 text-xs text-red-300"><Icon name="alert" className="mt-0.5" />{tr(lang, "الـ Backend مش شغال — شغّله الأول (شوف README).", "Backend not reachable — start it first (see README).")}</div>}
        <p className="mt-6 text-xs text-slate-400">{tr(lang, "نظام دعم قرار فقط — لا يتحكم في الماكينات. المساعد يستخرج ويسأل ويقترح؛ ما بيخترعش أرقام ولا بيحل بنفسه.", "Decision support only — it does not control machines. The assistant extracts, asks and suggests; it never invents numbers and never solves by itself.")}</p>
      </div>
      <div className="space-y-6 bg-navy p-8 md:col-span-3">
        <div>
          <h2 className="text-xl font-bold text-white">{tr(lang, "1 · اختار صناعتك", "1 · Choose your industry")}</h2>
          <Q q={inds}>{cards => <div className="mt-3 grid gap-3 md:grid-cols-3">{cards.map(c => {
            const on = pick?.id === c.id;
            return <button key={c.id} disabled={!c.available} onClick={() => { setPick(c); setName(""); }} className={`rounded-2xl p-4 text-start transition ${!c.available ? "cursor-not-allowed bg-white/10 text-slate-400" : on ? "bg-white ring-4 ring-cyan" : "bg-white hover:ring-2 hover:ring-cyan/60"}`}>
              <div className={`grid h-10 w-10 place-items-center rounded-lg ${on ? "bg-cyanDark text-white" : "bg-navy/5 text-navy"}`}><Icon name={INDUSTRY_ICON[c.id] ?? "factory"} size={22} /></div>
              <div className="mt-2 text-lg font-bold">{bi(lang, c.name)}</div>
              <p className="mt-1 text-xs leading-relaxed">{bi(lang, c.tagline)}</p>
              {c.available ? <ul className="mt-2 space-y-1 text-xs text-slate-600">{(lang === "ar" ? c.headline_problems_ar : c.headline_problems)?.slice(0, 2).map(x => <li key={x} className="flex gap-1.5"><Icon name="question" size={13} className="mt-1 shrink-0 text-cyanDark" />{x}</li>)}</ul>
                : <span className="mt-2 inline-block rounded-full bg-slate-700 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-200">{tr(lang, "قريباً", "coming later")}</span>}
            </button>; })}</div>}</Q>
        </div>
        {pick && <div className="rounded-2xl bg-white p-5">
          <h2 className="text-lg font-bold">{tr(lang, "2 · سمّي مساحة العمل", "2 · Name the workspace")} — {bi(lang, pick.name)}</h2>
          <div className="mt-2 flex gap-2"><input autoFocus value={name} onChange={e => setName(e.target.value)} onKeyDown={e => e.key === "Enter" && !create.isPending && create.mutate()} placeholder={tr(lang, `مثلاً: ${bi(lang, pick.name)} — القاهرة`, `e.g. ${bi(lang, pick.name)} — Cairo`)} className="flex-1 rounded-lg border p-2 text-sm" />
            <Btn disabled={create.isPending} onClick={() => create.mutate()}>{create.isPending ? "…" : <>{tr(lang, "افتح مساحة العمل", "Open workspace")} <Icon name="arrow" /></>}</Btn></div>
          <p className="mt-2 text-xs text-slate-500">{tr(lang, `الفترة: ${pick.planning_unit === "week" ? "أسبوع" : pick.planning_unit} · العملة الافتراضية: ${pick.currency}. هتلاقي جوه: شرح البيزنس، الجداول بمصطلحات صناعتك، مثال جاهز، ومساعد عارف كلام الصناعة.`, `Period: ${pick.planning_unit} · default currency: ${pick.currency}. Inside: the business model explained, tables in your industry's words, a ready example, and an assistant that knows the trade vocabulary.`)}</p>
          {create.isError && <div className="mt-2"><ErrorState error={create.error} /></div>}
        </div>}
        <div className="rounded-2xl bg-white/95 p-5">
          <h2 className="text-lg font-bold">{tr(lang, "أو افتح مساحة عمل موجودة", "Or open an existing workspace")}</h2>
          <div className="mt-2 space-y-2"><Q q={facs} empty={d => d.length === 0}>{d => <>{d.map(f => <button key={f.factory_id} onClick={() => r.push(`/f/${f.factory_id}`)} className="flex w-full items-center gap-3 rounded-lg border border-cyanDark bg-cyan/10 p-3 text-start text-sm font-semibold hover:bg-cyan/20">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-white text-navy"><Icon name={INDUSTRY_ICON[f.industry ?? "custom"] ?? "factory"} /></span><span className="flex-1">{f.name}</span><span className="rounded-full bg-navy px-2 py-0.5 text-[10px] uppercase text-white">{f.industry ?? "custom"}</span><span className="text-xs text-slate-500">{f.currency}</span></button>)}</>}</Q></div>
          <p className="mt-3 text-xs text-slate-400">{tr(lang, "أول مرة تفتح مساحة عمل هتظهر جولة تعريفية قصيرة.", "The first time you open a workspace a short guided tour appears.")}</p>
        </div>
      </div>
    </div>
  );
}
