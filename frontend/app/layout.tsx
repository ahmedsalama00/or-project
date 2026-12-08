import "./globals.css";
import Providers from "./providers";
import type { ReactNode } from "react";
export const metadata = { title: "Industrial Planning & Optimization (placeholder name)" };
export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="ar" dir="rtl"><body><Providers>{children}</Providers></body></html>;
}
