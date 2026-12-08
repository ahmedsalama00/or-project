"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import Card, { Btn } from "@/components/Card";
import StatusBadge from "@/components/StatusBadge";
import { ErrorState, Q } from "@/components/States";
import { PageHelp } from "@/components/Tour";
import IndustryPanel from "@/components/IndustryPanel";
import Icon, { INDUSTRY_ICON } from "@/components/Icon";
import { bi, useIndustry } from "@/lib/useIndustry";
import { getRun, getSummary, listRuns, loadDemoData } from "@/lib/api/client";
import { REQUIRED_ENTITIES } from "@/lib/api/types";
import { n } from "@/lib/fmt";
import { useLang, tr } from "@/lib/i18n";

export default function Dashboard() {
  const { id } = useParams<{ id: string }>(); const { lang } = useLang(); const qc = useQueryClient();
  const sum = useQuery({ queryKey: ["summary", id], queryFn: () => getSummary(id) });
  const { profile } = useIndustry(id);
  const runs = useQuery({ queryKey: ["runs", id], queryFn: () => listRuns(id) });
  const last = runs.data?.find(r => r.status === "DONE");
  const lastRun = useQuery({ enabled: !!last, queryKey: ["run", last?.run_id], queryFn: () => getRun(last!.run_id) });
  const demo = useMutation({ mutationFn: () => loadDemoData(id, (sum.data?.entity_counts && Object.values(sum.data.entity_counts).some(v => v > 0)) ? confirm(tr(lang, "المصنع فيه بيانات بالفعل — استبدالها بالبيانات التجريبية؟", "This factory already has data — replace it with the demo data?")) : false),
    onSuccess: () => qc.invalidateQueries() });
  const s = sum.data; const fin = lastRun.data?.result?.financials;
  const filled = s ? REQUIRED_ENTITIES.length - s.missing_entities.length : 0;
  const steps: { key: string; ar: string; en: string; href: string; done: boolean }[] = s ? [
    { key: "data", ar: "احكي عن مصنعك للمساعد (أو املأ الجداول / استورد ملف)", en: "Describe your factory to the assistant (or fill tables / import a file)", href: `/f/${id}/assistant`, done: s.complete },
    { key: "review", ar: "راجع القيم وأكّدها ثم شغّل أول تحسين", en: "Review the values, confirm, run the first optimization", href: `/f/${id}/review`, done: s.done_runs_count >= 1 },
    { key: "scenarios", ar: "شغّل سيناريو تاني (baseline أو what-if) وقارن", en: "Run a second scenario (baseline or what-if) and compare", href: `/f/${id}/scenarios`, done: s.done_runs_count >= 2 },
    { key: "explore", ar: "صدّر النتائج CSV وجرّب المساعد الذكي", en: "Export results to CSV and try the AI assistant", href: `/f/${id}/assistant`, done: false },
  ] : [];
  const qa = [["assistant", "اسأل المساعد الذكي", "Ask the AI assistant", "اكتب هدفك بالعربي أو الإنجليزي"], ["guided", "الإعداد الموجَّه", "Guided decision setup", "اختار نوع القرار وكمّل للمراجعة"], ["import", "استيراد Excel / CSV", "Import Excel / CSV", "ارفع ملف، راجع الأخطاء، احفظ"]];
  return <>
    <h1 className="flex items-center gap-2 text-2xl font-bold"><span className="grid h-8 w-8 place-items-center rounded-lg bg-navy text-white"><Icon name={INDUSTRY_ICON[profile?.id ?? "custom"] ?? "factory"} /></span>{tr(lang, "لوحة التحكم", "Dashboard")}{profile ? ` — ${bi(lang, profile.name)}` : ""}</h1>
    <PageHelp ar="لوحة التحكم بتلخّص حالة المصنع: البيانات كاملة ولا لأ، آخر تشغيل ونتيجته، وقائمة «ابدأ من هنا» اللي بتوجّهك للخطوة الجاية. كل الأرقام هنا جاية من تشغيل فعلي للمحرك، مفيش حاجة متخمّنة."
      en="The dashboard summarizes the factory: whether data is complete, the last run and its result, and a “Start here” checklist pointing to the next step. Every number here comes from an actual engine run — nothing is estimated." />
    {sum.isError && <ErrorState error={sum.error} onRetry={() => sum.refetch()} />}
    {profile && s && !s.complete && <IndustryPanel p={profile} />}
    {s && (
      <Card title={tr(lang, "ابدأ من هنا", "Start here")} className="border-s-4 border-cyanDark">
        <ol className="grid gap-2 md:grid-cols-4">{steps.map((st, k) => {
          const current = st.key === s.next_step;
          return <li key={st.key} className={`rounded-lg p-3 text-sm ${st.done ? "bg-green-50" : current ? "bg-cyan/10 ring-2 ring-cyanDark" : "bg-slate-50"}`}>
            <div className="flex items-center gap-2 font-semibold"><span className={`grid h-6 w-6 place-items-center rounded-full text-xs text-white ${st.done ? "bg-green-600" : current ? "bg-cyanDark" : "bg-slate-400"}`}>{st.done ? <Icon name="check" size={12} /> : k + 1}</span>{tr(lang, st.ar, st.en)}</div>
            {current && <Link href={st.href} className="mt-2 inline-block rounded bg-cyanDark px-3 py-1 text-xs font-semibold text-white">{tr(lang, "اذهب", "Go")} <Icon name="arrow" size={12} /></Link>}
          </li>; })}</ol>
        {!s.complete && <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <span>{tr(lang, "جداول ناقصة:", "Missing tables:")} <b>{s.missing_entities.join(", ")}</b></span>
          <Btn className="border border-cyanDark bg-white text-cyanDark" disabled={demo.isPending} onClick={() => demo.mutate()}>{demo.isPending ? "…" : profile ? tr(lang, `حمّل مثال ${bi(lang, profile.name)} (بيانات افتراضية موثقة)`, `Load the ${bi(lang, profile.name).toLowerCase()} example (documented synthetic data)`) : tr(lang, "حمّل بيانات تجريبية (صناعية)", "Load demo data (synthetic)")}</Btn>
          {profile && <span className="basis-full text-xs text-slate-500">{bi(lang, profile.demo_story)}</span>}
          {demo.isError && <ErrorState error={demo.error} />}
        </div>}
      </Card>
    )}
    <div className="grid gap-4 md:grid-cols-4">
      <Card><div className="text-sm text-slate-500">{tr(lang, "حالة آخر تشغيل", "Last run status")}</div><div className="mt-1">{last?.solver_status ? <StatusBadge status={last.solver_status} /> : "—"}</div><div className="mt-1 text-xs text-slate-400">{last?.label ?? ""}</div></Card>
      <Card><div className="text-sm text-slate-500">{tr(lang, "الربح المتوقع (آخر تشغيل)", "Expected profit (last run)")}</div><div className="text-2xl font-bold">{n(fin?.profit)} {s?.currency ?? ""}</div></Card>
      <Card><div className="text-sm text-slate-500">{tr(lang, "الميزانية المستخدمة", "Budget used")}</div><div className="text-2xl font-bold">{n(fin?.budget_used_pct)} %</div></Card>
      <Card><div className="text-sm text-slate-500">{tr(lang, "اكتمال البيانات", "Data completeness")}</div><div className="text-2xl font-bold">{filled} / {REQUIRED_ENTITIES.length}</div><div className="text-xs text-slate-400">{s?.entity_counts?.inventory ? `+ inventory (${s.entity_counts.inventory})` : tr(lang, "المخزون اختياري", "inventory optional")}</div></Card>
    </div>
    <div className="grid gap-4 md:grid-cols-2">
      <Card title={tr(lang, "إجراءات سريعة", "Quick actions")}><div className="space-y-2">{qa.map(([h, ar, en, sub]) => <Link key={h} href={`/f/${id}/${h}`} className="block rounded-lg bg-slate-100 p-3 hover:bg-cyan/10"><div className="font-semibold">{tr(lang, ar, en)}</div><div className="text-xs text-slate-500">{tr(lang, sub, "")}</div></Link>)}</div></Card>
      <Card title={tr(lang, "استغلال الماكينات والموارد — آخر تشغيل", "Machine & resource utilization — last run")}>
        {lastRun.data?.result?.utilization?.length ? <>{lastRun.data.result.utilization.map(u => <div key={u.machine} className="mb-2 flex items-center gap-2 text-sm"><span className="w-20 truncate" title={u.machine}>{u.machine}</span><div className="h-4 flex-1 rounded bg-slate-200" dir="ltr"><div className="h-4 rounded bg-cyanDark" style={{ width: `${Math.min(100, u.pct)}%` }} /></div><span className="w-14 text-end">{n(u.pct)}%</span></div>)}
          {(lastRun.data.result.resource_use ?? []).map(u => <div key={u.resource} className="mb-2 flex items-center gap-2 text-sm"><span className="w-20 truncate" title={`${u.resource} (${u.unit})`}>{u.resource}</span><div className="h-4 flex-1 rounded bg-slate-200" dir="ltr"><div className={`h-4 rounded ${u.pct >= 99.5 ? "bg-orange-500" : "bg-navy"}`} style={{ width: `${Math.min(100, u.pct)}%` }} /></div><span className="w-14 text-end">{n(u.pct)}%</span></div>)}
          <p className="text-xs text-slate-400">{tr(lang, "أزرق فاتح = ماكينات، كحلي = موارد مشتركة (عمالة/كهرباء/صهر/خزانات)؛ برتقالي = القيد اللي خلص (100%).", "Light blue = machines, navy = shared resources (labour / energy / melt shop / tanks); orange = the limit that is fully used (100%).")}</p></>
          : <p className="text-sm text-slate-500">{tr(lang, "لسه مفيش تشغيل.", "No run yet.")}</p>}
      </Card>
    </div>
    {profile && s?.complete && <IndustryPanel p={profile} compact />}
    <Card title={tr(lang, "آخر عمليات التحسين", "Recent optimization runs")}>
      <Q q={runs} empty={d => d.length === 0}>{d => (
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{["Run", "Scenario", "Method", "Source", "Status", `Profit (${s?.currency ?? ""})`, "Budget used", "Created", ""].map(h => <th key={h} className="bg-navy p-2 text-start text-white">{h}</th>)}</tr></thead>
          <tbody>{d.map(r => <tr key={r.run_id} className="border-t"><td className="p-2">{r.run_id.slice(0, 8)}</td><td>{r.scenario_name || "—"}</td><td>{r.method}</td><td className="text-xs">{r.input_source ?? "—"}</td><td>{r.solver_status ? <StatusBadge status={r.solver_status} /> : r.status}</td><td>{n(r.profit)}</td><td>{n(r.budget_used_pct)}%</td><td>{r.created_at ? new Date(r.created_at).toLocaleString() : "—"}</td><td><Link className="text-cyanDark" href={`/f/${id}/runs/${r.run_id}`}>{tr(lang, "افتح", "Open")} <Icon name="arrow" size={12} /></Link></td></tr>)}</tbody></table></div>)}</Q>
    </Card>
  </>;
}
