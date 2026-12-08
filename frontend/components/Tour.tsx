"use client";
import Icon from "@/components/Icon";
// First-run product tour: a bilingual step-by-step walkthrough of the whole system.
// Opens automatically the first time a factory workspace is opened (localStorage flag), can be re-opened
// from the sidebar "Take the tour" button, and every step can jump to the page it describes.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useLang, tr } from "@/lib/i18n";

export const TOUR_KEY = "ipo_tour_done_v2";

export interface TourStep { ar: string; en: string; titleAr: string; titleEn: string; href?: string; tipAr?: string; tipEn?: string }

export const TOUR_STEPS: TourStep[] = [
  { titleAr: "أهلاً بيك", titleEn: "Welcome", href: "",
    ar: "ده نظام دعم قرار لتخطيط الإنتاج: بياخد بيانات المصنع (ماكينات، خامات، طلب، ميزانية) ويطلّع خطة أسبوعية بتعظّم الربح باستخدام محرك رياضي (OR-Tools). النظام ما بيتحكمش في الماكينات، هو بيقترح وانت بتقرر.",
    en: "This is a decision-support system for production planning: it takes your factory data (machines, materials, demand, budget) and returns a weekly plan that maximizes profit using a mathematical engine (OR-Tools). It does not control machines — it recommends, you decide.",
    tipAr: "الجولة دي 8 خطوات، ممكن تقفلها في أي وقت وتفتحها تاني من زرار «جولة تعريفية» في القائمة.", tipEn: "8 short steps. Close any time and re-open from “Take the tour” in the sidebar." },
  { titleAr: "1 · مساحة العمل حسب الصناعة", titleEn: "1 · Industry workspace", href: "",
    ar: "انت في مساحة عمل لصناعة محددة (عطور أو حديد وصلب). لوحة التحكم بتشرح «نموذج البيزنس»: المشاكل الحقيقية اللي بنحلها، إزاي بنمثّل مصنعك (الخطوط = ماكينات، الصهر/الخزانات/الكهرباء/العمالة = موارد مشتركة)، القيود اللي المحرك بيحترمها، والقرارات الأربعة مرتّبة حسب أهميتها لصناعتك. وفيها قائمة «ابدأ من هنا» وزرار يحمّل مثال الصناعة (بيانات افتراضية موثقة).",
    en: "You are in a workspace for one industry (perfume or steel). The dashboard explains the business model: the real problems we solve, how your plant is modelled (lines = machines; melt shop / tanks / electricity / labour = shared resources), the limits the engine enforces, and the four decisions ranked for your industry. It also has the “Start here” checklist and a button that loads the industry example (documented synthetic data)." },
  { titleAr: "2 · بيانات المصنع", titleEn: "2 · Factory Data", href: "/data/machines",
    ar: "الجداول بمصطلحات صناعتك (مثلاً «خطوط الدرفلة» بدل «ماكينات»)، وكل جدول فيه «ليه مهم لمصنعك». 11 جدول: المنتجات، الماكينات، الخامات، المناطق، الموارد المشتركة، مسارات الإنتاج، BOM، استهلاك الموارد، المخزون، الطلب، الميزانية. أي قيمة غلط بتترفض فوراً مع اسم الحقل. الترتيب مهم: الجداول اللي ليها كود الأول.",
    en: "Tables in your industry's words (e.g. “Rolling lines” instead of “machines”), each with “why it matters for your plant”. 11 tables: products, machines, materials, regions, shared resources, routes, BOM, resource use, inventory, demand, budget. Invalid values are rejected immediately with the field name. Order matters: the tables that own a code come first.",
    tipAr: "مستعجل؟ زرار «حمّل بيانات تجريبية» في لوحة التحكم بيملأ الـ 9 جداول ببيانات صناعية (مُعلَّمة إنها تجريبية).", tipEn: "In a hurry? “Load demo data” on the dashboard fills all 9 tables with clearly-labelled synthetic data." },
  { titleAr: "3 · استيراد ملف", titleEn: "3 · Import File", href: "/import",
    ar: "عندك الداتا في Excel أو CSV؟ نزّل القالب، املاه، ارفعه. الـ Backend بيراجع الأعمدة وكل صف قبل ما يحفظ أي حاجة — لو فيه خطأ واحد مفيش حاجة بتتحفظ لحد ما تصلّحه.",
    en: "Have the data in Excel/CSV? Download the template, fill it, upload. The backend checks columns and every row before writing anything — one error means nothing is saved until you fix it." },
  { titleAr: "4 · المساعد الذكي", titleEn: "4 · AI Assistant", href: "/assistant",
    ar: "أسرع طريق: في تبويب «ابني مصنعي» احكي عن شغلك بالعربي أو الإنجليزي بمصطلحات صناعتك (فرن، درفلة، طن / خلاصة، كحول، خط تعبئة…). المساعد يبني كل الجداول من كلامك، يسأل بس عن اللي الصناعة دي فعلاً محتاجاه، ومع كل سؤال اقتراح صغير (نطاق معتاد أو مثال صياغة) — الاقتراح مش بيتطبق لوحده أبداً. لو كتبت رقم بعيد عن المعتاد (سعر الكيلو بدل الطن) بيحذّرك من غير ما يغيّره. تراجع وتعدّل، ثم «احفظ وشغّل».",
    en: "The fastest path: in the “Build my factory” tab describe your operation in Arabic or English using your trade words (furnace, rolling mill, ton / concentrate, alcohol, filling line…). The assistant builds every table from your words, asks only for what this industry really needs, and attaches a small suggestion to each question (typical range or an example phrasing) — a suggestion is never applied by itself. If a number is far from the usual range (price per kg instead of per ton) it warns you without changing it. Review & edit, then “Save & run”." },
  { titleAr: "5 · الإعداد الموجَّه", titleEn: "5 · Guided Setup", href: "/guided",
    ar: "اختار نوع القرار: أعلى ربح، أقل تكلفة، أكبر إنتاج، أو «هل أقدر أغطي كل الطلب بالميزانية؟» — الأربعة شغالين في المحرك. شوف الجداول المطلوبة وكمّل للمراجعة.",
    en: "Pick the decision type: maximize profit, minimize cost, maximize output, or “can I meet all demand within budget?” — all four are implemented in the engine. Check the required tables and continue to Review." },
  { titleAr: "6 · المراجعة والتأكيد", titleEn: "6 · Review & Confirm", href: "/review",
    ar: "أهم صفحة. بتشوف كل قيمة هتدخل للمحرك ومصدرها (ملف / أنت / افتراض)، تعدّل الميزانية أو سعة ماكينة، تختار سياسة الطلب، وتعلّم على كل صف. الزرار «تأكيد وتشغيل» ما بيفتحش غير لما تأكد كل حاجة.",
    en: "The most important page. Every value that goes into the engine is listed with its source (file / you / assumption). Edit budget or machine capacity, choose the demand policy, tick every row. “Confirm & run” stays disabled until everything is confirmed." },
  { titleAr: "7 · النتائج والسيناريوهات", titleEn: "7 · Results & Scenarios", href: "/scenarios",
    ar: "النتيجة: كميات الإنتاج لكل ماكينة، المشتريات، الشحن، الربح والتكاليف، استغلال الماكينات، وفحص مستقل لكل قيد. لو مفيش حل ممكن بتشوف السبب. في «السيناريوهات» قارن تشغيلين (مثلاً baseline ضد optimized) أو جرّب what-if: ميزانية مختلفة أو ماكينة واقفة.",
    en: "Results: production per machine, purchases, shipments, profit & costs, utilization, and an independent check of every constraint. If no plan is possible you see why. In Scenarios compare runs (e.g. baseline vs optimized) or try what-ifs: a different budget or a machine down." },
];

const Ctx = createContext<{ open: () => void }>({ open: () => {} });
export const useTour = () => useContext(Ctx);

export function TourProvider({ factoryId, children }: { factoryId: string; children: ReactNode }) {
  const { lang } = useLang(); const r = useRouter();
  const [open, setOpen] = useState(false); const [i, setI] = useState(0);
  useEffect(() => { if (typeof window !== "undefined" && !localStorage.getItem(TOUR_KEY)) setOpen(true); }, []);
  const close = useCallback(() => { setOpen(false); localStorage.setItem(TOUR_KEY, new Date().toISOString()); }, []);
  const start = useCallback(() => { setI(0); setOpen(true); }, []);
  const s = TOUR_STEPS[i]; const last = i === TOUR_STEPS.length - 1;
  return (
    <Ctx.Provider value={{ open: start }}>
      {children}
      {open && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-navy/60 p-4" role="dialog" aria-modal="true" onClick={close}>
          <div className="w-full max-w-xl rounded-2xl bg-white p-6 shadow-2xl" onClick={e => e.stopPropagation()}>
            <div className="mb-3 flex items-center gap-2">{TOUR_STEPS.map((_, k) => <span key={k} className={`h-1.5 flex-1 rounded ${k <= i ? "bg-cyanDark" : "bg-slate-200"}`} />)}</div>
            <div className="text-xs text-slate-500">{i + 1} / {TOUR_STEPS.length}</div>
            <h2 className="mt-1 text-xl font-bold">{tr(lang, s.titleAr, s.titleEn)}</h2>
            <p className="mt-3 leading-relaxed">{tr(lang, s.ar, s.en)}</p>
            {(s.tipAr || s.tipEn) && <p className="mt-3 flex items-start gap-2 rounded-lg bg-cyan/10 p-3 text-sm text-cyanDark"><Icon name="bulb" className="mt-0.5 shrink-0" />{tr(lang, s.tipAr ?? "", s.tipEn ?? "")}</p>}
            <div className="mt-5 flex flex-wrap items-center gap-2">
              <button onClick={close} className="text-sm text-slate-500 underline">{tr(lang, "تخطّي الجولة", "Skip tour")}</button>
              <span className="flex-1" />
              {s.href !== undefined && i > 0 && <button onClick={() => { r.push(`/f/${factoryId}${s.href}`); }} className="rounded-lg border border-cyanDark px-3 py-2 text-sm font-semibold text-cyanDark">{tr(lang, "افتح الصفحة دي", "Open this page")}</button>}
              <button disabled={i === 0} onClick={() => setI(i - 1)} className="rounded-lg border px-3 py-2 text-sm disabled:opacity-40">{tr(lang, "السابق", "Back")}</button>
              <button onClick={() => (last ? close() : setI(i + 1))} className="rounded-lg bg-cyanDark px-4 py-2 text-sm font-semibold text-white">{last ? tr(lang, "ابدأ الشغل", "Start working") : tr(lang, "التالي", "Next")}</button>
            </div>
          </div>
        </div>
      )}
    </Ctx.Provider>
  );
}

/** Collapsible "What is this page?" box used at the top of every screen. */
export function PageHelp({ ar, en, steps }: { ar: string; en: string; steps?: [string, string][] }) {
  const { lang } = useLang(); const [open, setOpen] = useState(false);
  return (
    <div className="rounded-xl border border-cyan/40 bg-cyan/5 text-sm">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 p-3 text-start font-semibold text-cyanDark">
        <span className="grid h-5 w-5 place-items-center rounded-full bg-cyanDark text-white"><Icon name="question" size={13} /></span>
        {tr(lang, "إيه الصفحة دي؟", "What is this page?")}<Icon name="chevronDown" className={`ms-auto transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && <div className="border-t border-cyan/30 p-3"><p className="leading-relaxed">{tr(lang, ar, en)}</p>
        {steps && <ol className="mt-2 list-decimal space-y-1 ps-5">{steps.map(([a, e], k) => <li key={k}>{tr(lang, a, e)}</li>)}</ol>}</div>}
    </div>
  );
}
