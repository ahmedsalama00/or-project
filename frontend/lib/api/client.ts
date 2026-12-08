import type { ApiErrorBody, Compare, ConfirmResult, ExtractResult, Factory, FactoryDraft, ImportPreview, IndustryCard, IndustryProfile, PayloadView, Run, RunRow, SaveResult, SetupView, Summary } from "./types";
export const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const V1 = `${BASE}/api/v1`;

export class ApiException extends Error {
  status: number;
  constructor(public body: ApiErrorBody, status = 0) { super(body.message); this.status = status; }
}
async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const b = await res.json().catch(() => null);
    throw new ApiException(b?.error ?? { code: "HTTP_ERROR", message: `${res.status} ${res.statusText}`, request_id: "-" }, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}
// Optional shared-secret auth (backend API_TOKEN). Stored by the /login page.
export const getToken = () => (typeof window === "undefined" ? "" : localStorage.getItem("api_token") ?? "");
export const setToken = (t: string) => { if (typeof window !== "undefined") { if (t) localStorage.setItem("api_token", t); else localStorage.removeItem("api_token"); } };
function authHeaders(): Record<string, string> { const t = getToken(); return t ? { Authorization: `Bearer ${t}` } : {}; }

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  const base: Record<string, string> = init?.body instanceof FormData ? {} : { "Content-Type": "application/json" };
  try { res = await fetch(V1 + path, { ...init, cache: "no-store", headers: { ...base, ...authHeaders(), ...(init?.headers as Record<string, string> | undefined) } }); }
  catch { throw new ApiException({ code: "NETWORK", message: "Cannot reach the backend. Is it running on " + BASE + "?", request_id: "-" }); }
  if (res.status === 401 && typeof window !== "undefined" && !location.pathname.startsWith("/login")) { location.href = "/login?next=" + encodeURIComponent(location.pathname); }
  return parse<T>(res);
}
const post = <T>(p: string, body: unknown) => req<T>(p, { method: "POST", body: JSON.stringify(body) });
const del = (p: string) => req<void>(p, { method: "DELETE" });

// meta
export const health = () => fetch(`${BASE}/health`, { cache: "no-store" }).then(r => r.json()) as Promise<{ status: string; version: string; database: string; ortools_available: boolean; ai: { mode: string; gemini_key_set: boolean }; auth_required: boolean; templates: string[] }>;
export const listTemplates = () => req<{ id: string; description: string; default_policy: string }[]>("/assistant/templates");
// Factory Setup from conversation (app/api/v1/setup.py)
export const setupMessage = (factory_id: string, message: string, session_id?: string) => post<SetupView>("/assistant/setup", { factory_id, message, session_id });
export const setupAnswer = (sid: string, answers: Record<string, unknown>) => post<SetupView>(`/assistant/setup/${sid}/answer`, { answers });
export const setupPutDraft = (sid: string, draft: FactoryDraft) => req<SetupView>(`/assistant/setup/${sid}/draft`, { method: "PUT", body: JSON.stringify({ draft }) });
export const setupCommit = (sid: string, opts: { replace?: boolean; run?: boolean; scenario_name?: string } = {}) =>
  req<{ ok: boolean; inserted: Record<string, number>; factory_id: string; template: string; demand_policy: string; run?: Run }>(
    `/assistant/setup/${sid}/commit?replace=${opts.replace ?? true}&run=${opts.run ?? true}&scenario_name=${encodeURIComponent(opts.scenario_name ?? "From conversation")}`, { method: "POST" });
// factories
export const listFactories = () => req<Factory[]>("/factories");
export const getFactory = (id: string) => req<Factory>(`/factories/${id}`);
export const createFactory = (name: string, currency = "EGP", industry = "custom") => post<Factory>("/factories", { name, currency, industry });
// industry workspaces
export const listIndustries = () => req<IndustryCard[]>("/industries");
export const getIndustry = (id: string) => req<IndustryProfile>(`/industries/${id}`);
export const getSummary = (id: string) => req<Summary>(`/factories/${id}/summary`);
export const loadDemoData = (id: string, replace = false) => req<{ inserted: Record<string, number> }>(`/factories/${id}/demo-data?replace=${replace}`, { method: "POST" });
// factory data
export const getData = (fid: string, entity: string) => req<Record<string, any>[]>(`/factories/${fid}/data/${entity}`);
export const saveRows = (fid: string, entity: string, rows: Record<string, unknown>[]) => post<SaveResult>(`/factories/${fid}/data`, { entity_type: entity, rows });
export const deleteRow = (fid: string, entity: string, rowId: string) => del(`/factories/${fid}/data/${entity}/${rowId}`);
export const clearEntity = (fid: string, entity: string) => del(`/factories/${fid}/data/${entity}`);
export const getPayload = (fid: string) => req<PayloadView>(`/factories/${fid}/payload`);
// import
export const templateUrl = (entity: string) => `${V1}/import/template/${entity}`;
export const importPreview = (file: File, entity: string) => { const f = new FormData(); f.append("file", file); f.append("entity_type", entity); return req<ImportPreview>("/import/preview", { method: "POST", body: f }); };
export const importSave = (fid: string, file: File, entity: string, replace = false) => { const f = new FormData(); f.append("file", file); f.append("entity_type", entity); f.append("factory_id", fid); f.append("replace", String(replace)); return req<SaveResult>("/import/save", { method: "POST", body: f }); };
// AI assistant: extract -> (answer)* -> confirm -> run with confirmed_input_id
export const extract = (fid: string, message: string, session_id?: string) => post<ExtractResult>("/assistant/extract", { factory_id: fid, message, session_id, context: {} });
export const answer = (session_id: string, answers: Record<string, unknown>) => post<ExtractResult>("/assistant/answer", { session_id, answers });
export const confirmSession = (session_id: string, opts: { budget?: number; demand_policy?: string; edited_parameters?: Record<string, unknown> } = {}) =>
  post<ConfirmResult>("/assistant/confirm", { session_id, edited_parameters: opts.edited_parameters ?? {}, budget: opts.budget, demand_policy: opts.demand_policy });
// runs
export interface RunRequest { scenario_name?: string; method?: "auto" | "ortools" | "baseline"; overrides?: Record<string, unknown>; confirmed_input_id?: string; template?: string }
export const createRun = (fid: string, r: RunRequest) => post<Run>("/optimization-runs", { factory_id: fid, confirmed: true, ...r });
export const getRun = (id: string) => req<Run>(`/optimization-runs/${id}`);
export const listRuns = (fid: string) => req<RunRow[]>(`/optimization-runs?factory_id=${fid}`);
export const compareRuns = (ids: string[]) => post<Compare>("/scenarios/compare", { run_ids: ids });
export async function exportRun(id: string) {
  const res = await fetch(`${V1}/optimization-runs/${id}/export`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ format: "csv" }) });
  if (!res.ok) return parse(res);
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: `run_${id.slice(0, 8)}.csv` }); a.click(); URL.revokeObjectURL(url);
}
