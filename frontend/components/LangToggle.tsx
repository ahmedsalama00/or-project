"use client";
import { useLang } from "@/lib/i18n";
export default function LangToggle() {
  const { lang, setLang } = useLang();
  return <button className="rounded border border-cyan px-3 py-1 text-sm" onClick={() => setLang(lang === "ar" ? "en" : "ar")}>{lang === "ar" ? "EN" : "عربي"}</button>;
}
