"use client";
import { ApiException } from "@/lib/api/client";
import { useLang, tr } from "@/lib/i18n";
export function LoadingSkeleton() {
  return <div className="space-y-2" aria-busy="true">{[0, 1, 2].map(i => <div key={i} className="h-8 animate-pulse rounded bg-slate-200" />)}</div>;
}
export function EmptyState({ message, actionLabel, onAction }: { message: string; actionLabel?: string; onAction?: () => void }) {
  return <div className="rounded border border-dashed p-6 text-center"><p>{message}</p>{actionLabel && <button onClick={onAction} className="mt-3 rounded bg-cyanDark px-4 py-2 text-white">{actionLabel}</button>}</div>;
}
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { lang } = useLang();
  const b = error instanceof ApiException ? error.body : { code: "UNKNOWN", message: String(error), request_id: "-", details: undefined };
  return (
    <div role="alert" className="rounded border border-red-300 bg-red-50 p-4">
      <p className="font-semibold text-red-800">{b.message}</p>
      <ul className="list-disc ps-5 text-sm">{b.details?.map((d, i) => <li key={i}>{[d.row && `#${d.row}`, d.field, d.issue].filter(Boolean).join(" · ")}</li>)}</ul>
      <p className="mt-1 text-xs text-slate-500">request_id: {b.request_id}</p>
      {onRetry && <button onClick={onRetry} className="mt-2 rounded bg-navy px-3 py-1 text-white">{tr(lang, "إعادة المحاولة", "Retry")}</button>}
    </div>
  );
}
// Wraps a react-query result: Loading | Error | Empty | data
export function Q<T>({ q, empty, children }: { q: { isLoading: boolean; isError: boolean; error: unknown; refetch: () => unknown; data?: T }; empty?: (d: T) => boolean; children: (d: T) => React.ReactNode }) {
  const { lang } = useLang();
  if (q.isLoading) return <LoadingSkeleton />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (q.data === undefined || (empty && empty(q.data))) return <EmptyState message={tr(lang, "لا توجد بيانات بعد.", "No data yet.")} />;
  return <>{children(q.data)}</>;
}
