// Mirrors the backend responses (backend/app). The frontend never computes optimization results.
export type SolverStatus = "OPTIMAL" | "FEASIBLE" | "TIME_LIMIT" | "INFEASIBLE" | "UNBOUNDED" | "ERROR";
export interface ApiErrorBody { code: string; message: string; details?: { row?: number; field?: string; issue?: string }[]; request_id: string }
export interface Factory { id: string; factory_id: string; name: string; currency: string; industry?: string; created_at?: string | null }

// Industry workspaces (backend/app/industries). Labels/hints only — the maths is the same for every industry.
export type Bi = { en: string; ar: string };
export interface IndustryCard { id: string; available: boolean; name: Bi; tagline: Bi; icon?: string; planning_unit?: string; currency?: string; headline_problems?: string[]; headline_problems_ar?: string[] }
export interface IndustryEntity { label: Bi; required: boolean; why: Bi; fields?: Record<string, Bi> }
export interface IndustryProfile extends IndustryCard {
  product_unit: string; description: Bi; how_we_model: Bi[]; entities: Record<string, IndustryEntity>;
  recommended_resources: { code: string; name: string; unit: string; why: Bi }[];
  constraints: ({ name: string } & Bi)[]; objectives: { template: string; title: Bi; why: Bi }[]; real_problems: Bi[];
  example_prompts: Bi; suggestions: Record<string, Bi>; glossary: Record<string, string>;
  sanity: Record<string, [number, number, string, Bi]>; demo_story: Bi;
}
export interface Summary extends Factory {
  entity_counts: Record<string, number>; missing_entities: string[]; complete: boolean;
  runs_count: number; done_runs_count: number; last_run: RunRow | null; next_step: "data" | "review" | "scenarios" | "explore";
}
export interface ConstraintCheck { name: string; lhs: number; op: string; rhs: number; ok: boolean; slack: number }
export interface Diagnostics { summary?: string[]; hint?: string | null; elastic?: unknown }
export interface OptResult {
  status: SolverStatus; method?: string; solver_backend?: string; model_version?: string; objective_value?: number | null; objective_label?: string; objective_sense?: string; template?: string;
  production_plan?: { product: string; machine: string; quantity: number }[];
  material_usage?: { material: string; consumed: number; from_stock: number; purchased: number; purchase_limit: number }[];
  shipments?: { product: string; region: string; quantity: number; demand: number; unmet: number }[];
  financials?: { revenue: number; production_cost: number; material_purchase_cost: number; transport_cost: number; resource_cost?: number; shortage_penalty: number; profit: number; cash_spent: number; budget: number; budget_used_pct: number };
  utilization?: { machine: string; used_hours: number; capacity_hours: number; pct: number }[];
  resource_use?: { resource: string; unit: string; used: number; capacity: number; pct: number; cost: number }[];
  constraint_checks?: ConstraintCheck[]; binding_constraints?: string[]; warnings?: string[];
  diagnostics?: Diagnostics | null; solve_time_ms?: number; error?: string | null; is_mock?: boolean;
}
export interface Run {
  run_id: string; factory_id: string; status: "RUNNING" | "DONE" | "FAILED"; template: string; model_version?: string; created_at: string;
  scenario_name: string; method: string; input_source?: string | null; solver_status: SolverStatus | null; objective_value: number | null;
  solve_time_ms: number | null; result: OptResult | null; input?: Record<string, any> | null; ortools_available?: boolean;
}
export interface RunRow {
  run_id: string; status: string; created_at: string | null; scenario_name: string | null; label: string; method: string | null; input_source?: string | null; template?: string | null; objective_label?: string | null; objective_sense?: string | null;
  solver_status: SolverStatus | null; objective_value?: number | null; profit: number | null; revenue?: number | null; total_cost?: number | null;
  cash_spent?: number | null; budget_used_pct: number | null; avg_utilization_pct?: number | null; demand_fulfilled_pct?: number | null; solve_time_ms: number | null;
}
export type Metric = RunRow;
export interface Compare { metrics: Metric[]; deltas: ({ run_id: string; vs: string } & Record<string, number | null | string>)[]; deltas_vs_first: Compare["deltas"]; warnings: string[] }
export interface ImportPreview { columns: string[]; suggested_mapping: Record<string, string | null>; sample_rows: Record<string, string | null>[]; errors: { row: number; field: string; issue: string }[] }
export interface SaveResult { inserted: number; errors: { row: number; field: string; issue: string }[] }

// AI assistant (backend/app/ai = Person 3 module + offline fallback)
export interface ExtractedField { value: unknown; unit?: string | null; source: "user" | "uploaded_file" | "assumption" | "missing" | string; confirmed: boolean }
export interface ClarificationQuestion { field: string; question_ar: string; question_en: string }
export interface ExtractResult {
  session_id: string; factory_id: string; state: "clarifying" | "ready" | "confirmed"; engine: "gemini" | "offline" | string;
  template: string; language: "ar" | "en" | string; fields: Record<string, ExtractedField>; extracted_parameters: Record<string, unknown>;
  missing_fields: string[]; missing_entities?: string[]; clarification_questions: ClarificationQuestion[];
  requires_user_confirmation: boolean; can_confirm: boolean; reply: string; is_mock?: boolean;
  messages: { role: "manager" | "assistant"; text: string }[];
}
export interface ModelPreview { template: string; decide: string[]; objective: string; constraints: string[]; assumptions: { field: string; value: unknown; note: string }[] }
export interface ConfirmResult { session_id: string; confirmed_input_id: string; payload: Record<string, any>; model_preview: ModelPreview }
export interface PayloadView { payload: Record<string, any>; complete: boolean; missing_entities: string[]; entity_counts: Record<string, number>; model_preview: ModelPreview | null }

// Factory Setup from conversation (backend/app/ai/factory_draft.py)
export interface FactoryDraft {
  business_name: string; business_type: string; language: string; currency: string; horizon: string;
  template: string | null; demand_policy: string | null; budget: number | null;
  products: { code: string; name: string; unit: string }[];
  machines: { code: string; name: string; capacity_hours: number | null }[];
  materials: { code: string; name: string; unit: string; purchase_cost: number | null; purchase_limit: number | null; stock: number | null }[];
  regions: { code: string; name: string; transport_capacity: number | null }[];
  routes: { product_code: string; machine_code: string; time_per_unit: number | null; cost_per_unit: number | null }[];
  bom: { product_code: string; material_code: string; qty_per_unit: number | null }[];
  demand: { product_code: string; region_code: string; quantity: number | null; price: number | null; ship_cost: number | null }[];
  resources: { code: string; name: string; unit: string; capacity: number | null; cost_per_unit: number | null }[];
  resource_usage: { product_code: string; resource_code: string; qty_per_unit: number | null }[];
  resources_declined: boolean;
  assumptions: string[]; notes: string[];
}
export interface SetupQuestion { field: string; path: string; question_ar: string; question_en: string; optional?: boolean; hint_en?: string; hint_ar?: string }
export interface SetupWarning { field: string; item: string; value: number; expected: string; note_en: string; note_ar: string }
export interface SetupView {
  session_id: string; factory_id: string; kind: "setup"; engine: string | null; state: "clarifying" | "ready" | "committed"; language: string;
  draft: FactoryDraft; rows: Record<string, Record<string, unknown>[]>; row_errors: { entity: string; row: number; field: string; issue: string }[];
  questions: SetupQuestion[]; missing_count: number; optional_count?: number; assumptions: string[]; warnings?: SetupWarning[]; counts: Record<string, number>; industry?: string | null; can_commit: boolean; reply: string;
  messages: { role: "manager" | "assistant"; text: string }[]; committed_run_id?: string | null;
}
export const TEMPLATE_META: Record<string, { ar: string; en: string; descAr: string; descEn: string; objective: string; policy: string }> = {
  maximize_profit_v1: { ar: "أعلى ربح", en: "Maximize Profit", descAr: "أفضل مزيج إنتاج وشراء وشحن في حدود الميزانية والسعة.", descEn: "Best mix of production, purchasing and shipping within budget and capacity.", objective: "profit", policy: "shortage_allowed" },
  minimize_cost_v1: { ar: "أقل تكلفة", en: "Minimize Cost", descAr: "تلبية الطلب بأقل تكلفة إجمالية (تشغيل + خامات + شحن).", descEn: "Serve demand at the lowest total cost (conversion + materials + transport).", objective: "total_cost", policy: "must_fulfil" },
  maximize_output_v1: { ar: "أكبر إنتاج", en: "Maximize Output", descAr: "أكبر عدد وحدات يمكن تسليمه ضمن السعة والخامات والميزانية.", descEn: "Deliver as many units as possible within capacity, materials and budget.", objective: "units_delivered", policy: "shortage_allowed" },
  meet_demand_v1: { ar: "تغطية كل الطلب بالميزانية؟", en: "Meet Demand Within Budget", descAr: "هل يمكن تلبية كل الطلب بالميزانية؟ لو لا، يشرح السبب.", descEn: "Can ALL demand be met within the budget? If not, it explains why.", objective: "total_cost", policy: "must_fulfil" },
};
export const OBJECTIVE_LABEL: Record<string, [string, string]> = { profit: ["الربح", "Profit"], total_cost: ["إجمالي التكلفة", "Total cost"], units_delivered: ["الوحدات المسلَّمة", "Units delivered"] };

export const ENTITY_FIELDS: Record<string, string[]> = {
  products: ["code", "name", "unit"], machines: ["code", "name", "capacity_hours"], materials: ["code", "name", "unit", "purchase_cost", "purchase_limit"],
  regions: ["code", "name", "transport_capacity"], routes: ["product_code", "machine_code", "time_per_unit", "cost_per_unit"],
  bom: ["product_code", "material_code", "qty_per_unit"], resources: ["code", "name", "unit", "capacity", "cost_per_unit"],
  resource_usage: ["product_code", "resource_code", "qty_per_unit"], inventory: ["item_type", "item_code", "quantity"],
  demand: ["product_code", "region_code", "quantity", "price", "ship_cost"], budget: ["horizon", "amount"],
};
export const ENTITIES = Object.keys(ENTITY_FIELDS);
export const REQUIRED_ENTITIES = ["products", "machines", "materials", "regions", "routes", "bom", "demand", "budget"];
// Short bilingual explanation per table (shown above the grid and in the tour)
export const ENTITY_HELP: Record<string, [string, string]> = {
  products: ["المنتجات اللي المصنع بيعملها (كود + اسم). الكود بيتستخدم في باقي الجداول.", "What the factory makes (code + name). The code is referenced by the other tables."],
  machines: ["الماكينات وسعة كل واحدة بالساعات في الأسبوع.", "Machines and their available hours per planning week."],
  materials: ["الخامات: سعر الشراء للوحدة والحد الأقصى اللي المورد يقدر يوفره في الأسبوع. المخزون الحالي يتسجل في Inventory.", "Raw materials: purchase cost per unit and the supplier limit per week. On-hand stock goes in Inventory."],
  regions: ["مناطق التوزيع وسعة الشحن لكل منطقة (وحدات/أسبوع).", "Delivery regions and their shipping capacity (units/week)."],
  routes: ["أي منتج يتصنع على أي ماكينة: الوقت للوحدة (ساعات) وتكلفة التحويل للوحدة (من غير الخامات).", "Which product runs on which machine: hours per unit and conversion cost per unit (materials excluded)."],
  bom: ["قائمة المواد: كمية كل خامة اللازمة لوحدة واحدة من المنتج.", "Bill of materials: material quantity needed per product unit."],
  resources: ["موارد مشتركة غير الماكينات: ساعات عمالة، كهرباء (MWh)، طن صهر، لتر خزانات… لكل واحد حد أسبوعي وتكلفة للوحدة (اختياري لو مفيش حدود).", "Shared limits besides machines: labour hours, electricity (MWh), melt-shop tons, tank litres… each with a weekly capacity and a cost per unit (optional if you have no such limits)."],
  resource_usage: ["كمية كل مورد مشترك اللي بتستهلكها وحدة واحدة من المنتج (مثلاً 0.62 MWh لكل طن).", "How much of each shared resource one product unit consumes (e.g. 0.62 MWh per ton)."],
  inventory: ["المخزون الحالي من المنتجات والخامات (مخزون الخامات بيقلل الشراء).", "Current stock of products and materials (material stock reduces purchasing)."],
  demand: ["طلب كل منطقة على كل منتج، سعر البيع، وتكلفة الشحن للوحدة.", "Demand per product and region, selling price, shipping cost per unit."],
  budget: ["الميزانية المتاحة للأسبوع (صف واحد).", "Cash available for the week (one row)."],
};
