// Small 16px line-icon set (SVG, currentColor). Replaces every emoji / text symbol in the UI.
import type { ReactNode } from "react";

export type IconName = "arrow" | "arrowBack" | "download" | "check" | "x" | "plus" | "info" | "chevronDown" | "chevronRight" | "compass" | "alert" | "bulb" | "question" | "target" | "flask" | "steel" | "wrench" | "factory" | "wave" | "dot" | "dotOutline";

const PATHS: Record<IconName, ReactNode> = {
  arrow: <path d="M3 8h10M9 4l4 4-4 4" />,
  arrowBack: <path d="M13 8H3M7 4L3 8l4 4" />,
  download: <path d="M8 2v8M5 7l3 3 3-3M3 13h10" />,
  check: <path d="M3 8.5l3 3 7-7" />,
  x: <path d="M4 4l8 8M12 4l-8 8" />,
  plus: <path d="M8 3v10M3 8h10" />,
  info: <><circle cx="8" cy="8" r="6.25" /><path d="M8 7v4M8 5.2v.1" /></>,
  chevronDown: <path d="M4 6l4 4 4-4" />,
  chevronRight: <path d="M6 4l4 4-4 4" />,
  compass: <><circle cx="8" cy="8" r="6.25" /><path d="M10.5 5.5l-1.6 3.4-3.4 1.6 1.6-3.4z" /></>,
  alert: <><path d="M8 2.5l6 11H2z" /><path d="M8 6.5v3M8 11.5v.1" /></>,
  bulb: <><path d="M5.5 10.5a4 4 0 115 0V12h-5z" /><path d="M6.5 14h3" /></>,
  question: <><circle cx="8" cy="8" r="6.25" /><path d="M6.2 6.3a1.9 1.9 0 113.1 1.5c-.8.6-1.3 1-1.3 1.9M8 11.8v.1" /></>,
  target: <><circle cx="8" cy="8" r="6.25" /><circle cx="8" cy="8" r="3.25" /><circle cx="8" cy="8" r="0.6" /></>,
  flask: <><path d="M6 2.5h4M7 2.5v4L3.5 12a1 1 0 00.9 1.5h7.2a1 1 0 00.9-1.5L9 6.5v-4" /><path d="M5 10h6" /></>,
  steel: <><path d="M2.5 11.5h11M4 11.5V7l4-2.5L12 7v4.5" /><path d="M6.5 11.5V8.5h3v3" /></>,
  wrench: <path d="M9.5 2.5a3.5 3.5 0 00-3.3 4.7L2.5 11l2.5 2.5 3.8-3.7A3.5 3.5 0 0013.5 6l-2 2-2-.5-.5-2 2-2a3.5 3.5 0 00-1.5-1z" />,
  factory: <><path d="M2.5 13.5V6l3.5 2.5V6l3.5 2.5V4h4v9.5z" /><path d="M5 11h1.5M8.5 11H10" /></>,
  wave: <><path d="M4 8.5V5a1 1 0 112 0v3M6 7.5V4a1 1 0 112 0v3.5M8 7V4.5a1 1 0 112 0V8M10 7.5a1 1 0 112 0v2.5a4 4 0 01-4 4H7.5a3.5 3.5 0 01-3-1.7L2.6 9.6a1 1 0 011.7-1L5.5 10" /></>,
  dot: <circle cx="8" cy="8" r="3.5" fill="currentColor" stroke="none" />,
  dotOutline: <circle cx="8" cy="8" r="3.5" />,
};

export default function Icon({ name, size = 16, className = "" }: { name: IconName; size?: number; className?: string }) {
  const flip = name === "arrow" || name === "arrowBack" || name === "chevronRight" ? " rtl:-scale-x-100" : "";
  return <svg width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={`inline-block shrink-0 align-[-0.15em] ${className}${flip}`}>{PATHS[name]}</svg>;
}

export const INDUSTRY_ICON: Record<string, IconName> = { perfume: "flask", steel: "steel", custom: "wrench" };
