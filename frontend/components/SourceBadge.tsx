export default function SourceBadge({ source }: { source: "user" | "file" | "assumption" }) {
  const c = { user: "bg-cyan/20 text-cyanDark", file: "bg-slate-200 text-slate-700", assumption: "bg-orange-100 text-orange-800" }[source];
  return <span className={`rounded px-2 py-0.5 text-xs ${c}`}>{source}</span>;
}
