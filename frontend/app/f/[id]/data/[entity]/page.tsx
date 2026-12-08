"use client";
import Icon from "@/components/Icon";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import Card, { Btn, Th } from "@/components/Card";
import { ErrorState, Q } from "@/components/States";
import { PageHelp } from "@/components/Tour";
import { clearEntity, deleteRow, getData, saveRows, templateUrl } from "@/lib/api/client";
import { ENTITIES, ENTITY_FIELDS, ENTITY_HELP } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";
import { bi, useIndustry } from "@/lib/useIndustry";

const HIDE = ["id", "factory_id"];
const NUMERIC = new Set(["capacity_hours", "purchase_cost", "purchase_limit", "transport_capacity", "time_per_unit", "cost_per_unit", "qty_per_unit", "quantity", "price", "ship_cost", "amount", "capacity"]);

export default function DataPage() {
  const { id, entity } = useParams<{ id: string; entity: string }>(); const { lang } = useLang(); const qc = useQueryClient();
  const q = useQuery({ queryKey: ["data", id, entity], queryFn: () => getData(id, entity) });
  const refs = useQueries({ queries: ["products", "machines", "materials", "regions", "resources"].map(e => ({ queryKey: ["data", id, e], queryFn: () => getData(id, e) })) });
  const { profile } = useIndustry(id); const ent = profile?.entities?.[entity];
  const code = new Map<string, string>(); refs.forEach(r => r.data?.forEach(x => code.set(String(x.id), String(x.code))));
  const [row, setRow] = useState<Record<string, string>>({}); const fields = ENTITY_FIELDS[entity] ?? [];
  const invalidate = () => { qc.invalidateQueries({ queryKey: ["data", id] }); qc.invalidateQueries({ queryKey: ["summary", id] }); };
  const save = useMutation({
    mutationFn: () => saveRows(id, entity, [Object.fromEntries(fields.map(f => [f, NUMERIC.has(f) && row[f] !== "" && row[f] !== undefined ? Number(row[f]) : row[f]]))]),
    onSuccess: r => { if (!r.errors.length) { setRow({}); invalidate(); } },
  });
  const del = useMutation({ mutationFn: (rid: string) => deleteRow(id, entity, rid), onSuccess: invalidate });
  const clear = useMutation({ mutationFn: () => clearEntity(id, entity), onSuccess: invalidate });
  const errs = save.data?.errors ?? [];
  const help = ENTITY_HELP[entity] ?? ["", ""];
  return <>
    <h1 className="text-2xl font-bold">{tr(lang, "بيانات المصنع", "Factory Data")} — {ent ? bi(lang, ent.label) : entity} <span className="text-base font-normal text-slate-400">({entity}{ent && !ent.required ? ` · ${tr(lang, "اختياري", "optional")}` : ""})</span></h1>
    <PageHelp ar="هنا بتدخل بيانات المصنع يدوياً جدول جدول. الـ Backend بيتحقق من كل صف (أرقام موجبة، أكواد موجودة) وبيرفض الصف الغلط مع اسم الحقل — مفيش حاجة بتتحفظ نص نص."
      en="Enter factory data manually, table by table. The backend validates every row (positive numbers, existing codes) and rejects a bad row naming the exact field — nothing is half-saved."
      steps={[["ابدأ بالمنتجات والماكينات والخامات والمناطق (الجداول اللي ليها كود).", "Start with products, machines, materials and regions (the tables that own a code)."], ["بعدين مسارات الإنتاج، BOM، المخزون، الطلب، الميزانية — دول بيشاوروا على الأكواد.", "Then routes, BOM, inventory, demand, budget — they reference those codes."], ["لما الـ 8 جداول المطلوبة تتملي، روح للمراجعة والتأكيد.", "When the 8 required tables are filled, go to Review & Confirm."]]} />
    <div className="flex flex-wrap gap-2">{ENTITIES.map(e => <Link key={e} href={`/f/${id}/data/${e}`} title={e} className={`rounded-full border px-4 py-1 text-sm ${e === entity ? "bg-navy text-white" : "bg-white"}`}>{profile?.entities?.[e] ? bi(lang, profile.entities[e].label) : e}</Link>)}
      <a href={templateUrl(entity)} className="ms-auto inline-flex items-center gap-1.5 rounded-lg border bg-white px-3 py-1 text-sm"><Icon name="download" />{tr(lang, "قالب CSV", "CSV template")}</a>
      <Link href={`/f/${id}/import`} className="rounded-lg border bg-white px-3 py-1 text-sm font-semibold">{tr(lang, "استيراد ملف", "Import file")}</Link></div>
    <p className="rounded-lg bg-slate-100 p-2 text-sm">{tr(lang, help[0], help[1])}</p>
    {ent && <div className="rounded-lg border border-cyan/50 bg-cyan/5 p-3 text-sm"><b>{tr(lang, "ليه الجدول ده مهم لـ", "Why this table matters for a")} {bi(lang, profile!.name)}:</b> {bi(lang, ent.why)}
      {ent.fields && <ul className="mt-1 grid gap-1 text-xs text-slate-600 md:grid-cols-2">{Object.entries(ent.fields).map(([f, h]) => <li key={f}><code className="rounded bg-white px-1">{f}</code> — {bi(lang, h)}</li>)}</ul>}</div>}
    <Card>
      <Q q={q} empty={d => d.length === 0}>{d => { const cols = Object.keys(d[0]).filter(c => !HIDE.includes(c)); return (
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{cols.map(c => <Th key={c}>{c.replace(/_id$/, "")}</Th>)}<Th>{""}</Th></tr></thead>
          <tbody>{d.map((r, i) => <tr key={r.id ?? i} className="border-t">{cols.map(c => <td key={c} className="p-2">{c.endsWith("_id") ? code.get(String(r[c])) ?? String(r[c]).slice(0, 8) : String(r[c])}</td>)}
            <td className="p-2 text-end"><button className="text-xs text-red-600" onClick={() => del.mutate(String(r.id))}>{tr(lang, "حذف", "Delete")}</button></td></tr>)}</tbody></table>
          <button className="mt-2 text-xs text-red-600" onClick={() => confirm(tr(lang, `حذف كل صفوف ${entity}؟`, `Delete all ${entity} rows?`)) && clear.mutate()}>{tr(lang, "حذف كل الصفوف", "Delete all rows")}</button></div>); }}</Q>
      {del.isError && <ErrorState error={del.error} />}
    </Card>
    <Card title={tr(lang, "إضافة صف", "Add a row")}>
      <div className="grid gap-3 md:grid-cols-4">{fields.map(f => <label key={f} className="text-sm font-semibold">{f}
        {f === "item_type" ? <select value={row[f] ?? ""} onChange={e => setRow({ ...row, [f]: e.target.value })} className="w-full rounded-lg border p-2 font-normal"><option value="">—</option><option>product</option><option>material</option></select>
          : <input value={row[f] ?? ""} onChange={e => setRow({ ...row, [f]: e.target.value })} inputMode={NUMERIC.has(f) ? "decimal" : undefined} className={`w-full rounded-lg border p-2 font-normal ${errs.some(x => x.field === f) ? "border-red-500" : ""}`} />}
        {errs.filter(x => x.field === f).map((x, i) => <span key={i} className="block text-xs font-normal text-red-600">{x.issue}</span>)}</label>)}</div>
      <Btn className="mt-3 bg-cyanDark text-white" disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? "…" : tr(lang, "حفظ", "Save")}</Btn>
      {save.data && !save.data.errors.length && <span className="ms-3 inline-flex items-center gap-1 text-sm text-green-700"><Icon name="check" />{tr(lang, "تم الحفظ", "Saved")}</span>}
      {save.isError && <div className="mt-2"><ErrorState error={save.error} /></div>}
    </Card>
  </>;
}
