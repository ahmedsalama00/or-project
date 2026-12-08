"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Btn } from "@/components/Card";
import { health, listFactories, setToken } from "@/lib/api/client";
import { useLang, tr } from "@/lib/i18n";

function LoginInner() {
  const { lang } = useLang(); const r = useRouter(); const next = useSearchParams().get("next") || "/";
  const [tok, setTok] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function submit() {
    setBusy(true); setErr(""); setToken(tok.trim());
    try { await listFactories(); r.push(next); }
    catch { setToken(""); setErr(tr(lang, "الرمز غير صحيح.", "Invalid token.")); }
    finally { setBusy(false); }
  }
  return (
    <div className="grid min-h-screen place-items-center bg-navy p-6">
      <div className="w-full max-w-md space-y-3 rounded-2xl bg-white p-8">
        <h1 className="text-2xl font-bold">{tr(lang, "تسجيل الدخول", "Sign in")}</h1>
        <p className="text-sm text-slate-600">{tr(lang, "الـ API محمي برمز مشترك (API_TOKEN في إعدادات الخادم). أدخله مرة واحدة على هذا الجهاز.", "The API is protected by a shared token (API_TOKEN in the server settings). Enter it once on this device.")}</p>
        <input type="password" className="w-full rounded-lg border p-2" value={tok} onChange={e => setTok(e.target.value)} onKeyDown={e => e.key === "Enter" && submit()} placeholder="API token" />
        {err && <p className="text-sm text-red-600">{err}</p>}
        <Btn className="w-full" disabled={!tok.trim() || busy} onClick={submit}>{busy ? "…" : tr(lang, "دخول", "Sign in")}</Btn>
        <button className="text-xs text-slate-400 underline" onClick={async () => { const h = await health().catch(() => null); alert(h ? (h.auth_required ? "auth_required: true" : "This server does not require a token.") : "backend unreachable"); }}>{tr(lang, "هل الخادم يطلب رمزاً؟", "Does this server require a token?")}</button>
      </div>
    </div>
  );
}
export default function Login() { return <Suspense fallback={null}><LoginInner /></Suspense>; }
