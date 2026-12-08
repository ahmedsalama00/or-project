"use client";
import Icon from "@/components/Icon";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import Card, { Btn, Th } from "@/components/Card";
import { ErrorState } from "@/components/States";
import { PageHelp } from "@/components/Tour";
import { importPreview, importSave, templateUrl } from "@/lib/api/client";
import { ENTITIES, ENTITY_FIELDS } from "@/lib/api/types";
import { useLang, tr } from "@/lib/i18n";

export default function ImportWizard() {
  const { id } = useParams<{ id: string }>(); const { lang } = useLang(); const r = useRouter(); const qc = useQueryClient();
  const [entity, setEntity] = useState("demand"); const [file, setFile] = useState<File | null>(null); const [replace, setReplace] = useState(false);
  const prev = useMutation({ mutationFn: (f: File) => importPreview(f, entity) });
  const save = useMutation({ mutationFn: () => importSave(id, file!, entity, replace), onSuccess: res => { if (!res.errors.length) { qc.invalidateQueries({ queryKey: ["data", id] }); qc.invalidateQueries({ queryKey: ["summary", id] }); r.push(`/f/${id}/data/${entity}`); } } });
  const p = prev.data; const errs = [...(p?.errors ?? []), ...(save.data?.errors ?? [])];
  const step = !p ? 1 : errs.length ? 3 : 4;
  return <>
    <h1 className="text-2xl font-bold">{tr(lang, "استيراد ملف", "Import File")} — {entity}</h1>
    <PageHelp ar="ارفع ملف Excel أو CSV لجدول واحد. الـ Backend بيطابق الأعمدة بالاسم، يراجع كل صف، ويعرض الأخطاء قبل الحفظ. لو فيه خطأ واحد مفيش حاجة بتتحفظ."
      en="Upload an Excel or CSV file for one table. The backend maps columns by name, validates every row and shows the errors before saving. One error means nothing is saved."
      steps={[["نزّل القالب عشان أسماء الأعمدة تبقى مظبوطة.", "Download the template so the column names are exact."], ["اختار الجدول وارفع الملف — هتشوف معاينة وأخطاء الصفوف.", "Pick the table and upload — you get a preview and row errors."], ["صلّح الملف وارفعه تاني لحد ما يبقى 0 أخطاء، ثم «تأكيد الاستيراد».", "Fix and re-upload until 0 errors, then “Confirm import”."], ["الترتيب: products, machines, materials, regions ثم routes, bom, inventory, demand, budget.", "Order: products, machines, materials, regions, then routes, bom, inventory, demand, budget."]]} />
    <div className="grid grid-cols-4 gap-2">{["Upload", "Check mapping", "Fix errors", "Confirm"].map((s, i) => <div key={s} className={`rounded-lg p-2 text-center text-sm font-semibold ${step === i + 1 ? "bg-navy text-white" : i + 1 < step ? "bg-cyan/20" : "bg-white"}`}>{i + 1} {s}</div>)}</div>
    <Card title={tr(lang, "1 · رفع الملف", "1 · Upload")}>
      <div className="flex flex-wrap items-center gap-3"><select value={entity} onChange={e => { setEntity(e.target.value); prev.reset(); save.reset(); }} className="rounded-lg border p-2">{ENTITIES.map(e => <option key={e}>{e}</option>)}</select>
        <a href={templateUrl(entity)} className="inline-flex items-center gap-1.5 rounded-lg border bg-white px-3 py-2 text-sm"><Icon name="download" />{tr(lang, "قالب", "Template")}</a>
        <input type="file" accept=".csv,.xlsx,.xls" onChange={e => { const f = e.target.files?.[0] ?? null; setFile(f); save.reset(); if (f) prev.mutate(f); }} />
        <label className="text-sm"><input type="checkbox" checked={replace} onChange={e => setReplace(e.target.checked)} /> {tr(lang, "استبدال الصفوف الحالية", "Replace existing rows")}</label></div>
      <p className="mt-2 text-xs text-slate-500">{tr(lang, "الأعمدة المطلوبة:", "Required columns:")} {ENTITY_FIELDS[entity].join(", ")}</p>
      {prev.isPending && <p className="mt-2 text-sm">…</p>}{prev.isError && <div className="mt-2"><ErrorState error={prev.error} /></div>}
    </Card>
    {p && <div className="grid gap-4 md:grid-cols-3">
      <Card className="md:col-span-2" title={`${tr(lang, "معاينة", "Preview")} — ${file?.name}`}>
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{p.columns.map(c => <Th key={c}>{c}</Th>)}</tr></thead><tbody>{p.sample_rows.map((row, i) => <tr key={i} className="border-t">{p.columns.map(c => <td key={c} className="p-2">{row[c] ?? ""}</td>)}</tr>)}</tbody></table></div>
        <h3 className="mt-4 font-semibold">{tr(lang, "ربط الأعمدة (بالاسم)", "Column mapping (by name)")}</h3>
        <div className="mt-2 space-y-1 text-sm">{Object.entries(p.suggested_mapping).map(([f, c]) => <div key={f} className="flex gap-2"><span className="w-40 rounded bg-slate-100 p-1">{f}</span><Icon name="arrow" className="text-slate-400" /><span className={c ? "" : "text-red-600"}>{c ?? tr(lang, "العمود مش موجود — سمّيه في الملف", "column not found — rename it in the file")}</span></div>)}</div>
      </Card>
      <Card title={`${tr(lang, "أخطاء التحقق", "Validation errors")} (${errs.length})`}>
        <div className="space-y-2">{errs.map((e, i) => <div key={i} className="rounded-lg border border-red-300 bg-red-50 p-2 text-sm"><b className="text-red-700">{e.row ? `Row ${e.row}` : "File"} · {e.field}</b><div>{e.issue}</div></div>)}</div>
        {!errs.length && <p className="text-sm font-semibold text-green-600">{tr(lang, "لا أخطاء — جاهز للحفظ", "No errors — ready to save")}</p>}
        <p className="mt-2 text-xs text-slate-500">{tr(lang, "مفيش حاجة بتتحفظ قبل ما الأخطاء تبقى صفر.", "Nothing is imported until the errors are zero.")}</p>
        <div className="mt-4 flex gap-2"><Btn disabled={errs.length > 0 || save.isPending} onClick={() => save.mutate()}>{save.isPending ? "…" : tr(lang, "تأكيد الاستيراد", "Confirm import")}</Btn>
          <Btn className="border bg-white" onClick={() => { prev.reset(); save.reset(); setFile(null); }}>{tr(lang, "رفع تاني", "Re-upload")}</Btn></div>
        {save.isError && <div className="mt-2"><ErrorState error={save.error} /></div>}
      </Card></div>}
  </>;
}
