"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import type { ReactNode } from "react";
import Icon, { INDUSTRY_ICON } from "@/components/Icon";
import LangToggle from "@/components/LangToggle";
import { TourProvider, useTour } from "@/components/Tour";
import { getFactory } from "@/lib/api/client";
import { useLang, tr } from "@/lib/i18n";

const NAV = [["", "لوحة التحكم", "Dashboard"], ["/data/machines", "بيانات المصنع", "Factory Data"], ["/import", "استيراد ملف", "Import File"], ["/assistant", "المساعد الذكي", "AI Assistant"], ["/guided", "الإعداد الموجَّه", "Guided Setup"], ["/review", "المراجعة والتأكيد", "Review & Confirm"], ["/scenarios", "السيناريوهات", "Scenarios"]];

function TourButton() {
  const { open } = useTour(); const { lang } = useLang();
  return <button onClick={open} className="mb-3 flex w-full items-center justify-center gap-2 rounded-lg border border-cyan/60 px-3 py-2 text-sm text-cyan hover:bg-navy2"><Icon name="compass" />{tr(lang, "جولة تعريفية", "Take the tour")}</button>;
}

export default function Shell({ children }: { children: ReactNode }) {
  const { id } = useParams<{ id: string }>(); const path = usePathname(); const { lang } = useLang();
  const f = useQuery({ queryKey: ["factory", id], queryFn: () => getFactory(id) });
  const base = `/f/${id}`;
  return (
    <TourProvider factoryId={id}>
      <div className="flex min-h-screen">
        <aside className="flex w-60 shrink-0 flex-col bg-navy p-4 text-white">
          <div className="mb-6"><div className="font-bold">Planning &amp; Optimization</div><div className="text-xs text-slate-400">{tr(lang, "المصنع", "Factory")}: {f.data?.name ?? "…"}</div>
            <div className="mt-1 inline-flex items-center gap-1 rounded-full bg-cyanDark/30 px-2 py-0.5 text-[10px] font-semibold uppercase text-cyan"><Icon name={INDUSTRY_ICON[f.data?.industry ?? "custom"] ?? "factory"} size={12} />{f.data?.industry ?? "custom"} {tr(lang, "مساحة عمل", "workspace")}</div></div>
          <nav className="flex-1 space-y-1">{NAV.map(([h, ar, en], k) => {
            const href = base + h; const on = h === "" ? path === base : path.startsWith(base + "/" + h.split("/")[1]);
            return <Link key={h} href={href} className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${on ? "border-s-4 border-cyan bg-navy2 font-semibold" : "text-slate-300 hover:bg-navy2"}`}><span className="grid h-5 w-5 place-items-center rounded-full bg-white/10 text-[10px]">{k + 1}</span>{tr(lang, ar, en)}</Link>;
          })}</nav>
          <TourButton />
          <LangToggle />
          <div className="mt-2 text-xs"><Link href="/" className="text-slate-400">{tr(lang, "تغيير المصنع", "Switch factory")}</Link></div>
        </aside>
        <main className="min-w-0 flex-1 space-y-4 p-6">{children}</main>
      </div>
    </TourProvider>
  );
}
