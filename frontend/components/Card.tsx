import type { ReactNode } from "react";
export default function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return <section className={`rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 ${className}`}>{title && <h2 className="mb-3 font-semibold">{title}</h2>}{children}</section>;
}
export const Btn = ({ children, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement>) => (
  <button {...p} className={`rounded-lg px-4 py-2 text-sm font-semibold disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400 ${p.className ?? "bg-cyanDark text-white"}`}>{children}</button>
);
export const Th = ({ children }: { children: ReactNode }) => <th className="bg-navy p-2 text-start text-sm font-semibold text-white">{children}</th>;
