"use client";
// The industry profile of the current factory (perfume / steel) or null for a custom workspace.
import { useQuery } from "@tanstack/react-query";
import { getFactory, getIndustry } from "@/lib/api/client";
import type { Bi, IndustryProfile } from "@/lib/api/types";
import type { Lang } from "@/lib/i18n";

export const bi = (lang: Lang, x?: Bi | null, fallback = "") => (x ? (lang === "ar" ? x.ar : x.en) : fallback);

export function useIndustry(factoryId: string): { profile: IndustryProfile | null; industryId: string; loading: boolean } {
  const f = useQuery({ queryKey: ["factory", factoryId], queryFn: () => getFactory(factoryId) });
  const id = f.data?.industry ?? "custom";
  const p = useQuery({ enabled: !!f.data && id !== "custom", queryKey: ["industry", id], queryFn: () => getIndustry(id) });
  return { profile: id !== "custom" && p.data ? p.data : null, industryId: id, loading: f.isLoading || p.isLoading };
}
