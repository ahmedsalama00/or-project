"use client";
import Icon from "@/components/Icon";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import Card, { Btn } from "@/components/Card";
import DraftTables from "@/components/DraftTables";
import { ErrorState } from "@/components/States";
import { PageHelp } from "@/components/Tour";
import { ApiException, answer, extract, setupAnswer, setupCommit, setupMessage, setupPutDraft } from "@/lib/api/client";
import type { ExtractResult, FactoryDraft, SetupView } from "@/lib/api/types";
import { TEMPLATE_META } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";
import { bi, useIndustry } from "@/lib/useIndustry";

const AR = /[\u0600-\u06FF]/;
const EXAMPLE_AR = "عندي مصنع عطور. ماكينات: خلط 40 ساعة، تعبئة 30 ساعة. منتجات: عود 500 زجاجة بسعر 300 جنيه، ورد 300 زجاجة بسعر 200. خامات: كحول 50 لليتر حد أقصى 1000، زجاجات 5 للقطعة حد أقصى 5000. عود يحتاج 0.08 لتر كحول. عود يحتاج 1 قطعة زجاجات. ورد يحتاج 0.08 لتر كحول. ورد يحتاج 1 قطعة زجاجات. عود على خلط 6 دقائق تكلفة 4. عود على تعبئة 3 دقائق تكلفة 2. ورد على خلط 5 دقائق تكلفة 4. ورد على تعبئة 3 دقائق تكلفة 2. ميزانية 100 ألف جنيه. عايز أعلى ربح.";
const EXAMPLE_EN = "I run a perfume factory. Machines: mixing 40 hours, bottling 30 hours. Products: Oud 500 bottles at 300 EGP, Rose 300 bottles at 200. Materials: alcohol 50 per litre max 1000, bottles 5 per piece max 5000. Oud needs 0.08 litre alcohol. Oud needs 1 piece bottles. Rose needs 0.08 litre alcohol. Rose needs 1 piece bottles. Oud on mixing 6 minutes cost 4. Oud on bottling 3 minutes cost 2. Rose on mixing 5 minutes cost 4. Rose on bottling 3 minutes cost 2. Budget 100k EGP. I want maximum profit.";

// ---------------------------------------------------------------- Mode A: build / update the factory from conversation
function SetupMode({ id }: { id: string }) {
  const { lang } = useLang(); const r = useRouter(); const qc = useQueryClient(); const { profile } = useIndustry(id);
  const example = profile ? (lang === "ar" ? profile.example_prompts.ar : profile.example_prompts.en) : (lang === "ar" ? EXAMPLE_AR : EXAMPLE_EN);
  const [v, setV] = useState(""); const [s, setS] = useState<SetupView | null>(null); const [ans, setAns] = useState<Record<string, string>>({});
  const [draft, setDraft] = useState<FactoryDraft | null>(null); const [dirty, setDirty] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const apply = (res: SetupView) => { setS(res); setDraft(res.draft); setDirty(false); setAns({}); };
  const send = useMutation({ mutationFn: (t: string) => setupMessage(id, t, s?.session_id), onSuccess: apply });
  const reply = useMutation({ mutationFn: () => { const o: Record<string, unknown> = {}; Object.entries(ans).forEach(([k, x]) => { if (x !== "") o[k] = isNaN(Number(x)) || k === "template" || k === "demand_policy" || k === "resources" ? x : Number(x); }); return setupAnswer(s!.session_id, o); }, onSuccess: apply });
  const save = useMutation({ mutationFn: () => setupPutDraft(s!.session_id, draft!), onSuccess: apply });
  const commit = useMutation({ mutationFn: () => setupCommit(s!.session_id, { replace: true, run: true }), onSuccess: res => { qc.invalidateQueries(); if (res.run) r.push(`/f/${id}/runs/${res.run.run_id}`); } });
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [s?.messages?.length]);
  const go = () => { if (!v.trim() || send.isPending) return; send.mutate(v); setV(""); };
  const isAr = s ? s.language === "ar" : lang === "ar";
  const aiDown = send.error instanceof ApiException && send.error.status === 503;
  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <Card className="flex min-h-[34rem] flex-col lg:col-span-2" title={`${tr(lang, "المحادثة", "Conversation")}${s?.engine ? ` · ${s.engine}` : ""}`}>
        <div className="flex-1 space-y-3 overflow-auto">
          {!s && <div className="space-y-2 text-sm text-slate-600">
            <p>{profile ? tr(lang, `احكي عن ${bi(lang, profile.name)} بتاعك بلغتك. المساعد عارف مصطلحات الصناعة (${Object.keys(profile.glossary).slice(0, 3).join("، ")}…) وهيسأل بس عن اللي ${bi(lang, profile.name)} فعلاً محتاجه، مع اقتراح صغير لكل سؤال.`, `Describe your ${bi(lang, profile.name).toLowerCase()} in your own words. The assistant knows the trade vocabulary (${Object.keys(profile.glossary).slice(0, 3).join(", ")}…) and asks only for what a ${bi(lang, profile.name).toLowerCase()} really needs, with a small suggestion for every question.`)
              : tr(lang, "احكي عن مصنعك بلغتك: المنتجات، الماكينات وساعاتها، الخامات وأسعارها، كل منتج محتاج إيه وبياخد كام وقت على أنهي ماكينة، الطلب والأسعار، الميزانية، وعايز تقرر إيه.", "Describe your business in your own words: products, machines and their hours, materials and prices, what each unit needs and how long it takes on which machine, demand and prices, budget, and what you want to decide.")}</p>
            {profile && <ul className="text-xs text-slate-500">{profile.how_we_model.slice(0, 3).map((x, i) => <li key={i} className="flex gap-1.5"><Icon name="dot" size={10} className="mt-1.5 shrink-0 text-slate-400" />{bi(lang, x)}</li>)}</ul>}
            <button className="rounded-lg border border-cyanDark px-3 py-1 text-xs text-cyanDark" onClick={() => setV(example)}>{profile ? tr(lang, `املأ مثال (${bi(lang, profile.name)})`, `Fill an example (${bi(lang, profile.name).toLowerCase()})`) : tr(lang, "املأ مثال (مصنع عطور)", "Fill an example (perfume factory)")}</button>
          </div>}
          {s?.messages.map((m, i) => <div key={i} dir={AR.test(m.text) ? "rtl" : "ltr"} className={`max-w-[92%] whitespace-pre-line rounded-2xl p-3 text-sm ${m.role === "manager" ? "ms-auto bg-cyanDark text-white" : "bg-slate-100"}`}>{m.text}</div>)}
          {send.isPending && <div className="text-sm text-slate-500">…</div>}
          {s && s.questions.length > 0 && <div className="rounded-xl border border-cyanDark p-3">
            <div className="mb-2 text-xs font-bold text-cyanDark">{tr(lang, `ناقص ${s.missing_count} معلومة — جاوب هنا أو اكتبها في رسالة:`, `${s.missing_count} item(s) missing — answer here or write them in a message:`)}{!!s.optional_count && <span className="ms-2 font-normal text-slate-500">(+{s.optional_count} {tr(lang, "اختياري", "optional")})</span>}</div>
            {s.questions.slice(0, 8).map(q => <div key={q.path} className={`mb-2 text-sm ${q.optional ? "rounded-lg border border-dashed border-slate-300 p-2" : ""}`} dir={isAr ? "rtl" : "ltr"}>
              <label className="font-semibold">{q.optional && <span className="me-1 rounded bg-slate-200 px-1 text-[10px] uppercase">{tr(lang, "اختياري", "optional")}</span>}{isAr ? q.question_ar : q.question_en}</label>
              {(isAr ? q.hint_ar : q.hint_en) && <div className="mt-0.5 flex items-start gap-1 text-xs text-cyanDark"><Icon name="bulb" size={13} className="mt-0.5 shrink-0" />{isAr ? q.hint_ar : q.hint_en}</div>}
              {q.path === "resources" && <div className="mt-1 flex gap-2"><input className="flex-1 rounded-lg border p-2" placeholder={tr(lang, "مثلاً: كهرباء 2200 ميجاوات تكلفة 2400، عمالة 9000 ساعة تكلفة 45", "e.g. electricity 2200 MWh cost 2400, labour 9000 hours cost 45")} value={ans[q.path] ?? ""} onChange={e => setAns({ ...ans, [q.path]: e.target.value })} /><button className="rounded-lg border px-2 text-xs" onClick={() => setAns({ ...ans, [q.path]: "no limits" })}>{tr(lang, "مفيش حدود", "No limits")}</button></div>}
              {q.path === "template" ? <select className="mt-1 w-full rounded-lg border p-2" value={ans[q.path] ?? ""} onChange={e => setAns({ ...ans, [q.path]: e.target.value })}><option value="">—</option>{Object.entries(TEMPLATE_META).map(([k, m]) => <option key={k} value={k}>{tr(lang, m.ar, m.en)}</option>)}</select>
                : q.path === "resources" ? null
                : ["products", "machines", "route", "bom", "demand", "resource_usage"].includes(q.field) && q.path.split(".").length <= 2 ? <input className="mt-1 w-full rounded-lg border p-2" placeholder={tr(lang, "اكتب الجملة هنا أو ضيف الصف في الجدول", "Write the sentence here, or add the row in the table")} value={ans[q.path] ?? ""} onChange={e => setAns({ ...ans, [q.path]: e.target.value })} />
                : <input className="mt-1 w-full rounded-lg border p-2" value={ans[q.path] ?? ""} onChange={e => setAns({ ...ans, [q.path]: e.target.value })} />}</div>)}
            {s.questions.length > 8 && <div className="text-xs text-slate-500">+{s.questions.length - 8} {tr(lang, "أسئلة أخرى", "more")}</div>}
            <Btn className="border bg-white text-cyanDark" disabled={reply.isPending || Object.values(ans).every(x => x === "")} onClick={() => reply.mutate()}>{tr(lang, "إرسال الإجابات", "Submit answers")}</Btn>
          </div>}
          <div ref={bottom} />
        </div>
        {send.isError && <ErrorState error={send.error} onRetry={() => send.reset()} />}
        {aiDown && <p className="text-sm text-orange-700">{tr(lang, "Gemini غير متاح — أدخل البيانات من «بيانات المصنع» أو حاول لاحقاً.", "Gemini unavailable — enter data via Factory Data or try again later.")}</p>}
        <div className="mt-3 flex gap-2"><textarea dir={AR.test(v) ? "rtl" : "ltr"} rows={3} value={v} onChange={e => setV(e.target.value)} onKeyDown={e => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), go())} placeholder={tr(lang, "اكتب هنا… (Enter للإرسال، Shift+Enter سطر جديد)", "Type here… (Enter to send, Shift+Enter new line)")} className="flex-1 rounded-xl border px-4 py-2 text-sm" /><Btn disabled={send.isPending} onClick={go}>{tr(lang, "إرسال", "Send")}</Btn></div>
      </Card>
      <Card className="lg:col-span-3" title={tr(lang, "اللي فهمته — راجع وعدّل أي رقم", "What I understood — review and edit any number")}>
        {!draft ? <p className="text-sm text-slate-500">{tr(lang, "الجداول هتظهر هنا بعد أول رسالة.", "Tables appear here after your first message.")}</p> : <>
          <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
            {Object.entries(s!.counts).map(([k, n]) => <span key={k} className={`rounded-full px-2 py-0.5 ${n ? "bg-cyan/20 text-cyanDark" : k.startsWith("resource") ? "bg-slate-100 text-slate-500" : "bg-red-100 text-red-700"}`}>{k}: {n}</span>)}
            {draft.template && <span className="rounded-full bg-navy px-2 py-0.5 text-white">{tr(lang, TEMPLATE_META[draft.template]?.ar ?? draft.template, TEMPLATE_META[draft.template]?.en ?? draft.template)}</span>}
          </div>
          <DraftTables draft={draft} onChange={d => { setDraft(d); setDirty(true); }} disabled={s?.state === "committed"} />
          {!!s!.warnings?.length && <div className="mt-2 rounded-lg border border-orange-300 bg-orange-50 p-2 text-xs text-orange-800"><b>{tr(lang, "تحذيرات (القيمة ما اتغيرتش — راجعها):", "Warnings (value left unchanged — please check):")}</b><ul className="list-disc ps-5">{s!.warnings!.map((w, i) => <li key={i}>{w.item}: {w.value} — {isAr ? w.note_ar : w.note_en} ({tr(lang, "المتوقع", "expected")} {w.expected})</li>)}</ul></div>}
          {s!.assumptions.length > 0 && <details className="mt-2 rounded-lg bg-orange-50 p-2 text-xs text-orange-800"><summary className="cursor-pointer font-semibold">{tr(lang, `افتراضات (${s!.assumptions.length}) — راجعها`, `Assumptions (${s!.assumptions.length}) — please check`)}</summary><ul className="list-disc ps-5">{s!.assumptions.map(a => <li key={a}>{a}</li>)}</ul></details>}
          {s!.row_errors.length > 0 && <div className="mt-2 rounded-lg bg-red-50 p-2 text-xs text-red-700">{s!.row_errors.map((e, i) => <div key={i}>{e.entity} #{e.row} {e.field}: {e.issue}</div>)}</div>}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {dirty && <Btn className="border bg-white text-cyanDark" disabled={save.isPending} onClick={() => save.mutate()}>{tr(lang, "حفظ تعديلات الجدول", "Save table edits")}</Btn>}
            <Btn disabled={!s!.can_commit || dirty || commit.isPending || s!.state === "committed"} onClick={() => confirm(tr(lang, "هيتم استبدال بيانات المصنع الحالية بالجداول دي وتشغيل أول تحسين. موافق؟", "This replaces the current factory data with these tables and runs the first optimization. Continue?")) && commit.mutate()}>{commit.isPending ? tr(lang, "جاري الحفظ والحل…", "Saving & solving…") : tr(lang, "احفظ في المصنع وشغّل التحسين", "Save to factory & run optimization")}</Btn>
            {!s!.can_commit && <span className="text-xs text-orange-700">{tr(lang, "كمّل الخانات البرتقالية الأول.", "Fill the orange cells first.")}</span>}
            {dirty && <span className="text-xs text-slate-500">{tr(lang, "احفظ التعديلات قبل التشغيل.", "Save edits before running.")}</span>}
          </div>
          {commit.isError && <div className="mt-2"><ErrorState error={commit.error} /></div>}
          <p className="mt-2 text-xs text-slate-400">{tr(lang, "المساعد بيستخرج بس. مفيش رقم بيتخمّن: الخانات البرتقالية أسئلة. المحرك الرياضي هو اللي بيحل بعد ما تضغط حفظ وتشغيل.", "The assistant only extracts. No number is guessed: orange cells are questions. The optimizer solves only after you press Save & run.")}</p>
        </>}
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Mode B: decide using the data already in the factory
function DecideMode({ id }: { id: string }) {
  const { lang } = useLang(); const r = useRouter();
  const [v, setV] = useState(tr(lang, "عايز أعظّم الربح الأسبوع ده بميزانية 500,000 جنيه.", "Maximize profit this week with a budget of 500,000 EGP."));
  const [s, setS] = useState<ExtractResult | null>(null); const [ans, setAns] = useState<Record<string, string>>({});
  const m = useMutation({ mutationFn: (t: string) => extract(id, t, s?.session_id), onSuccess: setS });
  const a = useMutation({ mutationFn: () => { const o: Record<string, unknown> = {}; Object.entries(ans).forEach(([k, x]) => { if (x !== "") o[k] = isNaN(Number(x)) ? x : Number(x); }); return answer(s!.session_id, o); }, onSuccess: res => { setS(res); setAns({}); } });
  const isAr = s ? s.language === "ar" : lang === "ar";
  return (
    <div className="grid gap-4 md:grid-cols-3">
      <Card className="flex min-h-[26rem] flex-col md:col-span-2" title={tr(lang, "اطلب قرار على بيانات المصنع الحالية", "Ask for a decision on the current factory data")}>
        <div className="flex-1 space-y-3 overflow-auto">
          {s?.messages?.map((x, i) => <div key={i} dir={AR.test(x.text) ? "rtl" : "ltr"} className={`max-w-[85%] whitespace-pre-line rounded-2xl p-3 text-sm ${x.role === "manager" ? "ms-auto bg-cyanDark text-white" : "bg-slate-100"}`}>{x.text}</div>)}
          {s && s.clarification_questions.length > 0 && <div className="rounded-xl border border-cyanDark p-3">
            {s.clarification_questions.map(q => <div key={q.field} className="mb-2 text-sm" dir={isAr ? "rtl" : "ltr"}><label className="font-semibold">{isAr ? q.question_ar : q.question_en}</label>
              {q.field === "demand_policy" ? <select className="mt-1 w-full rounded-lg border p-2" value={ans[q.field] ?? ""} onChange={e => setAns({ ...ans, [q.field]: e.target.value })}><option value="">—</option><option>shortage_allowed</option><option>must_fulfil</option></select>
                : <input className="mt-1 w-full rounded-lg border p-2" value={ans[q.field] ?? ""} onChange={e => setAns({ ...ans, [q.field]: e.target.value })} />}</div>)}
            <Btn className="border bg-white text-cyanDark" disabled={a.isPending} onClick={() => a.mutate()}>{tr(lang, "إرسال الإجابات", "Submit answers")}</Btn></div>}
        </div>
        {m.isError && <ErrorState error={m.error} onRetry={() => m.reset()} />}
        <div className="mt-3 flex gap-2"><textarea dir={AR.test(v) ? "rtl" : "ltr"} rows={2} value={v} onChange={e => setV(e.target.value)} className="flex-1 rounded-xl border px-4 py-2 text-sm" /><Btn disabled={m.isPending} onClick={() => { if (v.trim()) { m.mutate(v); setV(""); } }}>{tr(lang, "إرسال", "Send")}</Btn></div>
      </Card>
      <Card title={tr(lang, "المستخرَج", "Extracted")}>
        {s ? <div className="space-y-2 text-sm">
          {Object.entries(s.fields).map(([k, f]) => <div key={k} className="flex items-center justify-between rounded-lg bg-slate-100 p-2"><div><div className="text-xs text-slate-500">{k}</div><b>{f.value == null ? "—" : String(f.value)}{f.unit ? ` ${f.unit}` : ""}</b></div><span className="rounded bg-slate-200 px-2 py-0.5 text-xs">{f.source}</span></div>)}
          {!!s.missing_entities?.length && <p className="text-xs text-orange-700">{tr(lang, "جداول فاضية:", "Empty tables:")} {s.missing_entities.join(", ")} — {tr(lang, "استخدم تبويب «ابني مصنعي».", "use the “Build my factory” tab.")}</p>}
          <Btn className="w-full" disabled={!s.can_confirm} onClick={() => r.push(`/f/${id}/review?session=${s.session_id}`)}>{tr(lang, "مراجعة وتأكيد", "Review & confirm")} <Icon name="arrow" /></Btn>
        </div> : <p className="text-sm text-slate-500">—</p>}
      </Card>
    </div>
  );
}

export default function Assistant() {
  const { id } = useParams<{ id: string }>(); const { lang } = useLang();
  const [tab, setTab] = useState<"setup" | "decide">("setup");
  return <>
    <h1 className="text-2xl font-bold">{tr(lang, "المساعد الذكي", "AI Assistant")}</h1>
    <PageHelp ar="تبويبان: «ابني مصنعي» — احكي عن مصنعك (أي نوع: عطور، أغذية، أثاث…) والمساعد يبني كل الجداول من كلامك، يسأل عن الناقص فقط، تراجع وتعدّل، ثم يحفظ ويشغّل التحسين. «اطلب قرار» — لو بياناتك موجودة بالفعل، اكتب هدفك والمساعد يستخرج المعاملات ويوجهك للمراجعة. في الحالتين المساعد لا يحل ولا يخترع أرقاماً."
      en="Two tabs. “Build my factory”: describe your business (any kind: perfumes, food, furniture…) and the assistant builds all tables from your words, asks only for what is missing, lets you review & edit, then saves and runs the optimization. “Ask for a decision”: if your data already exists, state your goal; the assistant extracts the parameters and sends you to Review. In both, the assistant never solves and never invents numbers." />
    <div className="flex gap-2">{(["setup", "decide"] as const).map(t => <button key={t} onClick={() => setTab(t)} className={`inline-flex items-center gap-2 rounded-full border px-4 py-1.5 text-sm font-semibold ${tab === t ? "bg-navy text-white" : "bg-white"}`}><Icon name={t === "setup" ? "factory" : "target"} />{t === "setup" ? tr(lang, "ابني / حدّث مصنعي من الكلام", "Build / update my factory from conversation") : tr(lang, "اطلب قرار على البيانات الحالية", "Ask for a decision on current data")}</button>)}</div>
    {tab === "setup" ? <SetupMode id={id} /> : <DecideMode id={id} />}
  </>;
}
