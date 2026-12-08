"use client";
import Icon from "@/components/Icon";
// Editable view of the FactoryDraft the assistant built from the conversation.
// Every cell is editable; null cells are highlighted as "missing". Changes are pushed with PUT /assistant/setup/{sid}/draft.
import { useState } from "react";
import type { FactoryDraft } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";

type Row = Record<string, unknown>;
const SECTIONS: { key: keyof FactoryDraft; ar: string; en: string; cols: string[]; numeric: string[] }[] = [
  { key: "products", ar: "المنتجات", en: "Products", cols: ["code", "name", "unit"], numeric: [] },
  { key: "machines", ar: "الماكينات", en: "Machines", cols: ["code", "name", "capacity_hours"], numeric: ["capacity_hours"] },
  { key: "materials", ar: "الخامات", en: "Materials", cols: ["code", "name", "unit", "purchase_cost", "purchase_limit", "stock"], numeric: ["purchase_cost", "purchase_limit", "stock"] },
  { key: "regions", ar: "مناطق البيع", en: "Regions", cols: ["code", "name", "transport_capacity"], numeric: ["transport_capacity"] },
  { key: "routes", ar: "مسارات التصنيع (منتج × ماكينة)", en: "Routes (product × machine)", cols: ["product_code", "machine_code", "time_per_unit", "cost_per_unit"], numeric: ["time_per_unit", "cost_per_unit"] },
  { key: "bom", ar: "المكونات لكل وحدة (BOM)", en: "Bill of materials (per unit)", cols: ["product_code", "material_code", "qty_per_unit"], numeric: ["qty_per_unit"] },
  { key: "demand", ar: "الطلب والأسعار", en: "Demand & prices", cols: ["product_code", "region_code", "quantity", "price", "ship_cost"], numeric: ["quantity", "price", "ship_cost"] },
  { key: "resources", ar: "موارد مشتركة (عمالة، كهرباء، صهر، خزانات…)", en: "Shared resources (labour, energy, melt shop, tanks…)", cols: ["code", "name", "unit", "capacity", "cost_per_unit"], numeric: ["capacity", "cost_per_unit"] },
  { key: "resource_usage", ar: "استهلاك الموارد لكل وحدة", en: "Resource use per unit", cols: ["product_code", "resource_code", "qty_per_unit"], numeric: ["qty_per_unit"] },
];
const EMPTY: Record<string, Row> = {
  products: { code: "", name: "", unit: "unit" }, machines: { code: "", name: "", capacity_hours: null }, materials: { code: "", name: "", unit: "unit", purchase_cost: null, purchase_limit: null, stock: null },
  regions: { code: "", name: "", transport_capacity: null }, routes: { product_code: "", machine_code: "", time_per_unit: null, cost_per_unit: null }, bom: { product_code: "", material_code: "", qty_per_unit: null },
  demand: { product_code: "", region_code: "MAIN", quantity: null, price: null, ship_cost: null },
  resources: { code: "", name: "", unit: "h", capacity: null, cost_per_unit: 0 }, resource_usage: { product_code: "", resource_code: "", qty_per_unit: null },
};

export default function DraftTables({ draft, onChange, disabled }: { draft: FactoryDraft; onChange: (d: FactoryDraft) => void; disabled?: boolean }) {
  const { lang } = useLang();
  const [open, setOpen] = useState<Record<string, boolean>>({ products: true, machines: true, demand: true });
  const upd = (key: keyof FactoryDraft, i: number, col: string, raw: string, numeric: boolean) => {
    const list = [...(draft[key] as Row[])]; const v = raw === "" ? null : numeric ? Number(raw) : raw;
    list[i] = { ...list[i], [col]: numeric && raw !== "" && isNaN(Number(raw)) ? list[i][col] : v }; onChange({ ...draft, [key]: list });
  };
  const add = (key: keyof FactoryDraft) => onChange({ ...draft, [key]: [...((draft[key] as Row[] | undefined) ?? []), { ...EMPTY[key as string] }], ...(key === "resources" ? { resources_declined: false } : {}) });
  const del = (key: keyof FactoryDraft, i: number) => onChange({ ...draft, [key]: (draft[key] as Row[]).filter((_, k) => k !== i) });
  const num = (v: string) => (v === "" ? null : Number(v));
  return (
    <div className="space-y-3 text-sm">
      <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-2 md:grid-cols-4">
        <label className="text-xs font-semibold">{tr(lang, "الميزانية", "Budget")}<input disabled={disabled} className={`w-full rounded border p-1 font-normal ${draft.budget == null ? "border-orange-400 bg-orange-50" : ""}`} value={draft.budget ?? ""} onChange={e => onChange({ ...draft, budget: num(e.target.value) })} /></label>
        <label className="text-xs font-semibold">{tr(lang, "العملة", "Currency")}<input disabled={disabled} className="w-full rounded border p-1 font-normal" value={draft.currency} onChange={e => onChange({ ...draft, currency: e.target.value })} /></label>
        <label className="text-xs font-semibold">{tr(lang, "الفترة", "Horizon")}<input disabled={disabled} className="w-full rounded border p-1 font-normal" value={draft.horizon} onChange={e => onChange({ ...draft, horizon: e.target.value })} /></label>
        <label className="text-xs font-semibold">{tr(lang, "سياسة الطلب", "Demand policy")}<select disabled={disabled} className="w-full rounded border p-1 font-normal" value={draft.demand_policy ?? ""} onChange={e => onChange({ ...draft, demand_policy: e.target.value || null })}><option value="">{tr(lang, "— افتراضي —", "— default —")}</option><option value="shortage_allowed">shortage_allowed</option><option value="must_fulfil">must_fulfil</option></select></label>
      </div>
      {SECTIONS.map(sec => { const rows = (draft[sec.key] as Row[] | undefined) ?? []; const missing = rows.reduce((a, r) => a + sec.cols.filter(c => r[c] == null || r[c] === "").length, 0); return (
        <div key={sec.key as string} className="rounded-lg border bg-white">
          <button className="flex w-full items-center gap-2 p-2 text-start font-semibold" onClick={() => setOpen({ ...open, [sec.key]: !open[sec.key as string] })}>
            <Icon name="chevronRight" size={14} className={`text-slate-400 transition-transform ${open[sec.key as string] ? "rotate-90" : ""}`} />{tr(lang, sec.ar, sec.en)}<span className="rounded-full bg-slate-200 px-2 text-xs">{rows.length}</span>
            {missing > 0 && <span className="rounded-full bg-orange-100 px-2 text-xs text-orange-800">{missing} {tr(lang, "ناقص", "missing")}</span>}</button>
          {open[sec.key as string] && <div className="overflow-x-auto px-2 pb-2">
            <table className="w-full text-xs"><thead><tr>{sec.cols.map(c => <th key={c} className="bg-navy p-1 text-start text-white">{c}</th>)}<th className="bg-navy" /></tr></thead>
              <tbody>{rows.map((r, i) => <tr key={i} className="border-t">{sec.cols.map(c => <td key={c} className="p-0.5">
                <input disabled={disabled} className={`w-full rounded border p-1 ${r[c] == null || r[c] === "" ? "border-orange-400 bg-orange-50" : "border-slate-200"}`} value={r[c] == null ? "" : String(r[c])} onChange={e => upd(sec.key, i, c, e.target.value, sec.numeric.includes(c))} placeholder="?" /></td>)}
                <td className="p-0.5 text-center"><button disabled={disabled} className="text-red-600" onClick={() => del(sec.key, i)} aria-label="remove row"><Icon name="x" size={14} /></button></td></tr>)}</tbody></table>
            <button disabled={disabled} className="mt-1 text-xs text-cyanDark" onClick={() => add(sec.key)}>+ {tr(lang, "إضافة صف", "add row")}</button>
          </div>}
        </div>); })}
    </div>
  );
}
