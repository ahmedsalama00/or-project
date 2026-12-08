# Industrial Planning & Optimization System

> Decision-support web application for factory managers: it turns validated factory data (machines, materials,
> shared resources, demand, budget) into a weekly production / purchasing / distribution plan — maximize profit,
> minimize cost, maximize output or check whether all demand can be met — solved by a mathematical optimization
> engine (Google OR-Tools), with an AI assistant that understands Arabic and English.
>
> **v1.4 — industry workspaces.** The manager first picks an industry: **Perfume factory** or **Steel & iron factory**
> (a *Custom* option is planned). Each workspace speaks that industry's language, asks only for what that business really
> needs, suggests typical values without ever applying them, ships a documented synthetic example, and solves the real weekly
> planning problem of that industry (melt-shop / electricity limits for steel; concentrate shipment / tank volume for perfume).
>
> *Project name is a placeholder.* The system **recommends** — it does not control machines and it is not an ERP/MES.

| Document | What it covers |
|---|---|
| **this README** | everything: concept, architecture, how to run (dev / Docker), the user journey, every API endpoint, data model, AI design, tests, deployment, operations, troubleshooting, what each team member built |
| [`optimization-core/README.md`](optimization-core/README.md) | the Operations Research part: mathematical model, OR-Tools implementation, heuristic baseline, validator, diagnostics, sensitivity, CLI, tests |
| [`optimization-core/docs/formulation.md`](optimization-core/docs/formulation.md) | the full MILP formulation (sets, parameters, variables, objective, constraints) |
| [`sample-data/data_dictionary.md`](sample-data/data_dictionary.md) | field-by-field definition of the dataset, units, assumptions |
| [`docs/contracts/`](docs/contracts) | JSON Schemas of the optimizer input / output and the AI extraction result |

---

## Table of contents

1. [What the system does](#1-what-the-system-does) · [1b. Industry workspaces](#1b-industry-workspaces-perfume--steel)
2. [Architecture](#2-architecture)
3. [Quick start (5 minutes, no database server, no API key)](#3-quick-start)
4. [Running with Docker (production-style)](#4-running-with-docker)
5. [Configuration](#5-configuration)
6. [The user journey — screen by screen](#6-the-user-journey)
7. [Backend API reference](#7-backend-api-reference)
8. [Data model](#8-data-model)
9. [Optimization engine (summary)](#9-optimization-engine)
10. [AI assistant design](#10-ai-assistant-design)
11. [Frontend](#11-frontend)
12. [Tests and quality gates](#12-tests-and-quality-gates)
13. [Deployment & operations](#13-deployment--operations)
14. [Repository layout](#14-repository-layout)
15. [Who built what & integration history](#15-who-built-what--integration-history)
16. [Known limitations & roadmap](#16-known-limitations--roadmap)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. What the system does

A factory manager has a week to plan: how many units of each product to make on each machine, how much raw material
to buy, how much to ship to each sales region — under machine-hour limits, material stock and supplier limits,
transport capacity, customer demand and a cash budget. Doing this by hand (or in a spreadsheet) gives a *feasible*
plan at best, rarely the *best* one.

The system:

1. **Collects the data** — manual entry, Excel/CSV import, or a conversation with the AI assistant.
2. **Validates everything** — every row is checked (positive numbers, codes that exist); nothing is half-saved.
3. **Shows the manager exactly what will be optimized** (Review & Confirm) and requires explicit confirmation.
4. **Solves a Mixed-Integer Linear Program** (OR-Tools) that maximizes
   `revenue − conversion cost − material purchases − transport − shortage penalty`.
5. **Returns an explainable plan**: production per machine, purchases, shipments, financials, machine utilization,
   an *independent* check of every constraint, which constraints are binding, and — if no plan exists — why.
6. **Compares scenarios**: baseline (greedy heuristic) vs optimized, what-ifs (budget, machine down, demand policy).

### Three ways to interact

| Method | Screen | What happens |
|---|---|---|
| **AI assistant** | `/f/{id}/assistant` | Manager writes in Arabic/English → Gemini (or the offline extractor) extracts goal + numbers → missing items become questions → manager reviews & confirms → engine solves |
| **Guided setup** | `/f/{id}/guided` → `/review` | Pick a decision type, see required inputs, confirm, run |
| **Manual / file** | `/f/{id}/data/*`, `/f/{id}/import` | Type rows or upload Excel/CSV; validation before save |

### The AI rule (enforced in code)

Gemini **never** invents numbers, never writes constraints, never generates or executes optimization code, never
decides the solution. It only turns natural language into a structured JSON (`ExtractionResult`). The deterministic
backend validates it, attaches facts from the factory tables, asks for what is missing, and only after the manager's
confirmation calls the optimizer. See §10.

---

## 1b. Industry workspaces (perfume · steel)

The landing page no longer asks for "a factory name"; it asks **which industry you are in**. Two workspaces are ready,
a third ("Custom") is visible but disabled until a later version:

| Workspace | id | What it knows | Example that ships with it (SYNTHETIC, documented) |
|---|---|---|---|
| **Perfume factory** 🧴 | `perfume` | SKUs in bottles; filling lines = machines; maceration tank litres, packaging hours, labour, QC hours = shared resources; concentrate (kg, import shipment limit), alcohol (litre, permit), bottles/pumps/boxes; distributors/online/retail channels | 4 SKUs (EDP 50/100, EDT 100, body mist 200), 2 filling lines, 8 materials, 4 resources, 3 channels, 1.2 M EGP/week. The order book needs ≈140 kg of concentrate but the shipment is 120 kg → the plan must choose which SKUs get it. |
| **Steel & iron factory** 🏭 | `steel` | products in tons; rolling lines = machines; melt shop (liquid-steel tons), electricity (MWh), natural gas, labour = shared resources; scrap / billets / ferroalloys / electrodes / lime with yield loss in the BOM; contractor delivery zones in tons | 4 products (rebar Ø12/Ø16, wire rod, angle from bought billets), 3 mills, 5 materials, 4 resources, 3 zones, 80 M EGP/week. Contracts total 4,300 t but the melt shop pours 3,000 t and the electricity contract is 2,200 MWh → the plan must drop or shift tonnage. |

A workspace does **not** change the mathematics (one model for all industries, see §9). It changes:

* **Vocabulary & "why"** — every table is labelled in the industry's words (*Rolling lines*, *Charge mix per ton*,
  *Concentrate, alcohol & packaging components*) and explains why that business needs it. Optional tables are marked
  optional; nothing is asked "just because the field exists".
* **Business model panel** (dashboard) — the real planning problems of that industry, how the plant is mapped onto the
  model, the limits the engine enforces and the four decisions ranked by relevance (e.g. steel: *best product mix per MWh /
  per ton of melt capacity* first; perfume: *which SKUs get the concentrate*).
* **Assistant intake** — the industry glossary is added to the Gemini prompt and to the offline parser (`mill`, `furnace`,
  `ton`, `scrap` / `filling line`, `concentrate`, `bottle`, `tank`…); every open question carries a **small suggestion**
  (typical range or an example sentence) that is *never applied by itself*; values far outside the typical range
  (a rebar price per kg instead of per ton) produce a **warning without changing the value**; and the assistant asks the
  one extra question the industry really needs — *"besides the machines, do you have weekly limits such as melt shop tons /
  MWh / labour hours?"* — which can be answered with the numbers or with "no limits".
* **Example data** — *Load demo data* loads the industry example; it is labelled synthetic everywhere.

Endpoints: `GET /api/v1/industries` (cards), `GET /api/v1/industries/{id}` (full profile), `POST /api/v1/factories`
now takes `industry` (`perfume` | `steel` | `custom`). Profiles live in `backend/app/industries/{perfume,steel}.py`;
adding an industry = adding one module (name, description, `how_we_model`, `entities`, `recommended_resources`,
`constraints`, `objectives`, `real_problems`, `example_prompts`, `suggestions`, `glossary`, `glossary_regex`, `sanity`, `demo`).

### Shared resources (new in model 1.3.0)

Machines are not the only capacity in a plant. A **shared resource** is anything consumed per unit produced with a
weekly limit and an optional cost per unit: labour hours, electricity (MWh), natural gas, liquid-steel tons of the
melt shop, maceration tank litres, QC lab hours. Two tables (`resources`, `resource_usage`), one constraint
`resource[g]: Σ_p usage[p,g] · Σ_m x[p,m] ≤ capacity[g]`, and the cost `Σ_g cost[g] · used[g]` is counted in cash, in the
budget and in the objective. Results report `resource_use` (used / capacity / % / cost) next to machine utilization, the
validator checks every resource, and infeasibility diagnostics name the resource that breaks.

---

## 2. Architecture

```
 ┌─────────────┐  HTTPS/JSON  ┌──────────────────────────────────────────────────────────┐
 │  Frontend   │ ───────────► │  Backend API  (FastAPI, Python 3.11+)                      │
 │  Next.js 14 │              │                                                            │
 │  React 18   │              │  app/api/v1/*          routers (factories, data, import,   │
 │  Tailwind   │              │                         assistant, optimization-runs)       │
 │  react-query│              │  app/services/                                              │
 │  Recharts   │              │    data_service        row validation, code→id, all-or-none │
 │  AR / EN    │              │    import_service      CSV/XLSX → rows (pandas)             │
 └─────────────┘              │    payload_builder     DB rows → optimizer payload (pure)   │
                              │    assistant_service   AI engine selection + post-process   │
                              │    run_tools           solve / compare / export (pure)      │
                              │    optimization_service  snapshot + persist (SQLAlchemy)    │
                              │  app/ai/               Gemini client, prompts, schemas,     │
                              │                        offline_extractor (no-key fallback)  │
                              │  app/models, alembic   PostgreSQL (prod) / SQLite (dev)     │
                              └───────────────┬──────────────────────────────┬─────────────┘
                                              │ import                        │
                              ┌───────────────▼──────────────┐   ┌───────────▼───────────┐
                              │  optimization-core (optcore) │   │  Google Gemini API    │
                              │  OR-Tools MILP · heuristic   │   │  (optional)           │
                              │  validator · diagnostics     │   └───────────────────────┘
                              └──────────────────────────────┘
```

Design principles:

* **Separation of trust**: AI = language understanding only; backend = validation and orchestration; `optcore` =
  mathematics. The frontend never computes results.
* **Reproducibility**: every run stores the exact input snapshot (`optimization_inputs.payload`) and the full result;
  solving the snapshot again gives the same objective.
* **Fail soft**: an infeasible model is a normal `DONE` run with `solver_status = INFEASIBLE` and a diagnosis; only
  exceptions produce `FAILED`. Missing OR-Tools → labelled heuristic fallback, never a silent wrong answer.
* **Portable storage**: PostgreSQL in production (Alembic migrations), SQLite for zero-setup development
  (`app/db/types.py` maps UUID/JSONB to portable types).

---

## 3. Quick start

Prerequisites: Python 3.11+ and Node 18+ (20 recommended). No database server and no API key needed.

```bash
# ---------- backend ----------
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt                          # FastAPI, SQLAlchemy, pandas, ortools, google-genai, ../optimization-core
cp .env.example .env                                     # defaults: SQLite file ./dev.db, AI offline
python -m seed.seed_sample_factory                       # creates "Demo Factory (synthetic)" with all 9 tables
python -m seed.seed_sample_factory steel                 # or an industry workspace example: steel | perfume (11 tables)
uvicorn app.main:app --reload --port 8000
#   http://localhost:8000/docs     Swagger UI — every endpoint is callable
#   http://localhost:8000/health   {"ortools_available": true, "ai": {"mode": "offline"}, ...}

# ---------- frontend (second terminal) ----------
cd frontend
npm install
cp .env.local.example .env.local                         # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                                              # http://localhost:3000
```

Open <http://localhost:3000>, click **Demo Factory (synthetic)**. The first time a factory is opened the **guided
tour** appears (8 steps, Arabic/English); afterwards the dashboard's **"Start here"** checklist always shows the next
step. You can re-open the tour from the sidebar ("Take the tour").

Smoke test without the UI:

```bash
FID=$(curl -s localhost:8000/api/v1/factories | python -c "import sys,json; print(json.load(sys.stdin)[0]['factory_id'])")
curl -s -X POST localhost:8000/api/v1/optimization-runs -H "Content-Type: application/json" \
     -d "{\"factory_id\":\"$FID\",\"confirmed\":true,\"scenario_name\":\"smoke\"}" | python -m json.tool | head -30
```

To use **Gemini** instead of the offline extractor: put `GEMINI_API_KEY=...` in `backend/.env` and restart.

---

## 4. Running with Docker

`docker-compose.yml` starts PostgreSQL 16, the API (runs `alembic upgrade head`, optionally seeds the demo factory)
and the production build of the frontend.

```bash
cp .env.example .env                 # set POSTGRES_PASSWORD; optionally GEMINI_API_KEY; PUBLIC_API_URL if not localhost
docker compose up --build -d
docker compose logs -f api           # wait for "Application startup complete"
# http://localhost:3000  (UI)   http://localhost:8000/docs  (API)
```

Notes:

* `PUBLIC_API_URL` is baked into the frontend build (browsers call the API directly). If users reach the UI through a
  domain, set it to the public API URL (e.g. `https://api.example.com`) and add the UI origin to `CORS_ORIGINS`.
* `SEED_DEMO_FACTORY=true` creates the demo factory once (idempotent).
* The backend image runs as a non-root user, has a `HEALTHCHECK`, and serves with `uvicorn --workers $WEB_CONCURRENCY`.
* Build the images individually: `docker build -f backend/Dockerfile -t ipo-backend .` (context = repo root) and
  `docker build -t ipo-frontend --build-arg NEXT_PUBLIC_API_URL=... frontend`.

---

## 5. Configuration

### Backend (`backend/.env`, all optional)

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./dev.db` | SQLAlchemy URL. SQLite → tables are created at startup. PostgreSQL (`postgresql://user:pass@host:5432/db`) → run `alembic upgrade head`. |
| `AUTO_CREATE_TABLES` | `false` | Create tables at startup even on PostgreSQL (single-container demos). Prefer Alembic. |
| `GEMINI_API_KEY` | empty | Enables Gemini. Empty → offline rule-based extractor. |
| `GEMINI_MODEL_NAME` | `gemini-2.5-flash` | Gemini model name. |
| `API_TOKEN` | empty | Optional shared secret; when set, `/api/v1/*` requires `Authorization: Bearer <token>`. |
| `AI_MODE` | `auto` | `auto` (Gemini if key set, else offline) · `gemini` (Gemini only; 503 `AI_UNAVAILABLE` if it fails) · `offline` (never call Gemini — CI, demos). |
| `SOLVER_TIME_LIMIT` | `30` | Seconds given to OR-Tools per run (payload `time_limit_seconds`). |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated browser origins. |

### Frontend (`frontend/.env.local`)

| Variable | Default | Meaning |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Base URL of the API as seen from the browser. |

---

## 6. The user journey

Every screen has a collapsible **"What is this page?"** help box (Arabic/English) and the sidebar numbers the steps.

| # | Screen | Route | Purpose | Backend calls |
|---|---|---|---|---|
| 0 | Choose industry / Login | `/`, `/login` | **Pick an industry workspace** (Perfume · Steel · Custom-disabled) and name it, or open an existing workspace (industry badge); API health; `/login` stores the API token when required | `GET /industries`, `GET /factories`, `POST /factories {industry}`, `GET /health` |
| 1 | Dashboard | `/f/{id}` | **Business model panel** (real problems · how we model your plant · limits · decisions ranked), **Start-here checklist**, KPIs of the last run, machine **and resource** utilization, recent runs, **Load the industry example** when tables are empty | `GET /factories/{id}/summary`, `GET /optimization-runs?factory_id`, `POST /factories/{id}/demo-data` |
| 2 | Factory Data | `/f/{id}/data/{entity}` | 11 tables labelled in the industry's words with *why this table matters*, add/delete rows, per-field validation, CSV template download; `resources` / `resource_usage` / `inventory` optional | `GET/POST /factories/{id}/data`, `DELETE …/{row_id}`, `GET /import/template/{entity}` |
| 3 | Import File | `/f/{id}/import` | Upload → column mapping → row errors → save (all-or-nothing, optional replace) | `POST /import/preview`, `POST /import/save` |
| 4 | AI Assistant | `/f/{id}/assistant` | **Build my factory**: chat in AR/EN with the industry glossary → live editable draft tables (orange = missing) → questions **with a suggestion each**, optional *resources* question with a "No limits" button, **range warnings** → Save & run. **Ask for a decision**: parameters on existing data → Review | `POST /assistant/setup…`, `POST /assistant/extract`, `POST /assistant/answer` |
| 5 | Guided Setup | `/f/{id}/guided` | Four decision types **ranked for the industry with the business reason** → required inputs status (industry labels) → Review | `GET /factories/{id}/summary` |
| 6 | Review & Confirm | `/f/{id}/review[?session=]` | Exact optimizer input with sources (file/user/assumption), editable budget / capacities / policy / penalty, model preview in words, tick-all-then-run; optional baseline run | `GET /factories/{id}/payload`, `POST /assistant/confirm`, `POST /optimization-runs` |
| 7 | Results | `/f/{id}/runs/{run_id}` | Status badge, KPIs, production matrix (product × machine), utilization chart, **shared resources table (used / available / % / cost)**, materials & purchases, cost breakdown (incl. resources), shipments, constraint checks (binding marked), infeasibility diagnosis, CSV export | `GET /optimization-runs/{id}`, `POST …/export` |
| 8 | Scenarios | `/f/{id}/scenarios` | Select ≥2 runs → metrics table with deltas + chart; create what-if (budget, machine capacity, demand policy, method) | `POST /scenarios/compare`, `POST /optimization-runs` |

**First-run tour** (`frontend/components/Tour.tsx`): opens automatically when a workspace is opened for the first time
(flag `ipo_tour_done_v2` in `localStorage`), 8 bilingual steps, each with an "Open this page" button; re-openable from
the sidebar.

**Source badges** (Review, Assistant): `file`/`uploaded_file` = from the factory tables · `user` = typed or chosen by the
manager · `assumption` = default that must be ticked consciously (horizon = 1 week, cost convention, shortage penalty).

---

## 7. Backend API reference

Base URL `http://localhost:8000`, prefix `/api/v1`. Interactive docs at `/docs`. Authentication is optional: set `API_TOKEN` and every `/api/v1` call must carry
`Authorization: Bearer <API_TOKEN>` (401 `UNAUTHORIZED` otherwise; `/health` and `/docs` stay open). The frontend has a `/login` page for it. Error envelope for every non-2xx:

```json
{"error": {"code": "VALIDATION_ERROR", "message": "…", "details": [{"field": "…", "issue": "…"}], "request_id": "uuid"}}
```
Codes: `NOT_FOUND` 404 · `CONFLICT` 409 · `VALIDATION_ERROR` 422 · `AI_UNAVAILABLE` 503 · `INTERNAL_ERROR` 500.

### Meta
| Method & path | Returns |
|---|---|
| `GET /health` (also `/api/v1/health`) | `{status, version, database, optimizer{model_version, ortools_available}, ortools_available, ai{mode, gemini_key_set}}` |

### Industries
| Method | Path | Purpose |
|---|---|---|
| GET | `/industries` | cards for the landing page: `perfume`, `steel` (available) + `custom` (available=false) |
| GET | `/industries/{id}` | full profile (description, how_we_model, entities with label/why/fields, recommended_resources, constraints, objectives, real_problems, example_prompts, suggestions, glossary, sanity, demo_story) |

### Factories
| Method & path | Body / query | Returns |
|---|---|---|
| `POST /factories` | `{name, currency="EGP"}` | `{id, factory_id, name, currency, created_at}` (201) |
| `GET /factories` | — | list of the above |
| `GET /factories/{id}` | — | one factory |
| `GET /factories/{id}/summary` | — | `{…factory, entity_counts{9 tables}, missing_entities[], complete, runs_count, done_runs_count, last_run, next_step: data\|review\|scenarios\|explore}` |
| `POST /factories/{id}/demo-data?replace=false` | — | loads the synthetic dataset; 409 if data exists and `replace` is false |
| `GET /factories/{id}/payload` | — | `{payload (exact optimizer input), complete, missing_entities, entity_counts, model_preview{decide[], objective, constraints[], assumptions[]}}` |

### Factory data (manual entry)
| Method & path | Body | Returns |
|---|---|---|
| `GET /factories/{id}/data/schema` | — | per entity: `{fields[{name,type,required,rule}], references[]}` |
| `POST /factories/{id}/data` | `{entity_type, rows:[{…}]}` | `{inserted, errors[{row, field, issue}]}` — **all-or-nothing**; row errors come back as HTTP 200 with `inserted: 0` |
| `GET /factories/{id}/data/{entity}` | — | rows (with `id`; foreign keys as `*_id`) |
| `DELETE /factories/{id}/data/{entity}/{row_id}` | — | 204 |
| `DELETE /factories/{id}/data/{entity}` | — | 204 (clear table) |

Entities and columns (`backend/app/schemas/factory_data.py`):

| entity | columns | rules |
|---|---|---|
| `products` | `code, name` | |
| `machines` | `code, name, capacity_hours` | `capacity_hours > 0` (hours / week) |
| `materials` | `code, name, purchase_cost, purchase_limit` | `≥ 0` |
| `regions` | `code, name, transport_capacity` | `≥ 0` (units / week) |
| `routes` | `product_code, machine_code, time_per_unit, cost_per_unit` | `time > 0`, cost = conversion only |
| `bom` | `product_code, material_code, qty_per_unit` | `> 0` |
| `inventory` | `item_type (product\|material), item_code, quantity` | material stock feeds the model |
| `demand` | `product_code, region_code, quantity, price, ship_cost` | `≥ 0` |
| `budget` | `horizon, amount` | `amount > 0`; the first row is used |

Upload order: `products, machines, materials, regions` → `routes, bom, inventory, demand, budget` (codes must exist:
`unknown code 'X'` otherwise).

### Import (Excel / CSV)
| Method & path | Form fields | Returns |
|---|---|---|
| `GET /import/template/{entity}` | — | CSV with the exact header |
| `POST /import/preview` | `file`, `entity_type` | `{columns, suggested_mapping{field: column\|null}, sample_rows, errors[{row, field, issue}]}` — nothing written; `row: 0` = column missing |
| `POST /import/save` | `file`, `entity_type`, `factory_id`, `replace=false` | same as manual save |

### Factory Setup from conversation — build the whole factory by talking (any kind of business)
| Method & path | Body / query | Returns |
|---|---|---|
| `GET  /assistant/templates` | — | the four decision templates with description and default demand policy |
| `POST /assistant/setup` | `{factory_id, message, session_id?}` | **draft view**: `{session_id, state clarifying\|ready\|committed, engine gemini\|offline, language, draft (FactoryDraft), rows (nine tables), row_errors, questions[{field, path, question_ar, question_en}], missing_count, assumptions[], counts, can_commit, reply, messages[]}` |
| `POST /assistant/setup/{sid}/answer` | `{answers: {path: value}}` (paths come from `questions`) | draft view |
| `PUT  /assistant/setup/{sid}/draft` | `{draft: FactoryDraft}` (tables edited in the UI) | draft view |
| `POST /assistant/setup/{sid}/commit?replace=true&run=true&scenario_name=` | — | writes products, machines, materials, regions, routes, bom, inventory, demand, budget (all-or-nothing, parents first), sets factory currency, and optionally solves the first run with the template the owner asked for → `{inserted, template, demand_policy, run}`; **422** while any question is open |
| `GET  /assistant/setup/{sid}` | — | draft view |

`FactoryDraft` (`backend/app/ai/factory_draft.py`): business_name, business_type, language, currency, horizon, template, demand_policy, budget,
products[{code,name,unit}], machines[{code,name,capacity_hours}], materials[{code,name,unit,purchase_cost,purchase_limit,stock}],
regions[{code,name,transport_capacity}], routes[{product_code,machine_code,time_per_unit,cost_per_unit}], bom[{product_code,material_code,qty_per_unit}],
demand[{product_code,region_code,quantity,price,ship_cost}], assumptions[], notes[]. Every unknown value is `null` and becomes a question — the AI never invents a number.

### AI assistant — decision parameters on existing data
| Method & path | Body | Returns |
|---|---|---|
| `POST /assistant/extract` | `{factory_id, message, session_id?, context?}` | `{session_id, state clarifying\|ready, engine gemini\|offline, template, language, fields{name:{value,unit,source,confirmed}}, extracted_parameters, missing_fields[], missing_entities[], clarification_questions[{field, question_ar, question_en}], can_confirm, reply, messages[]}`; 503 if `AI_MODE=gemini` and Gemini fails |
| `POST /assistant/answer` | `{session_id, answers{field: value \| {value, unit}}}` | same shape |
| `POST /assistant/confirm` | `{session_id, edited_parameters?, budget?, demand_policy?}` | `{confirmed_input_id, payload, model_preview}` — freezes the exact payload; no solving |

### Optimization runs
| Method & path | Body | Returns |
|---|---|---|
| `POST /optimization-runs` | `{factory_id, confirmed: true \| confirmed_input_id, template?: maximize_profit_v1\|minimize_cost_v1\|maximize_output_v1\|meet_demand_v1, scenario_name?, method: auto\|ortools\|baseline, overrides?, payload?}` | full run (201). 422 if not confirmed, data incomplete or payload invalid. Cost templates default to `demand_policy = must_fulfil` |
| `GET /optimization-runs/{run_id}` | — | `{run_id, factory_id, status RUNNING\|DONE\|FAILED, template, model_version, scenario_name, method, input_source guided\|ai_assistant\|manual, created_at, solver_status, objective_value, solve_time_ms, input (snapshot), result, ortools_available}` |
| `GET /optimization-runs?factory_id=` | — | list of run summaries (newest first) |
| `GET /factories/{id}/optimization-runs` | — | `{runs:[…]}` (same rows) |
| `POST /optimization-runs/{run_id}/export` | `{format:"csv"}` | CSV (financials, plan, materials, shipments, utilization, checks) |
| `POST /scenarios/compare` | `{run_ids:[…]}` | `{metrics[], deltas[] (vs first run), warnings[]}` |

`overrides` keys: `budget`, `demand_policy` (`shortage_allowed` \| `must_fulfil`), `shortage_penalty`,
`machine_capacity {code: hours}`, `demand_scale`, `cost_convention`, `horizon_label`, `time_limit_seconds`.
For backward compatibility `scenario_name`, `method` and `overrides` may also be nested inside `payload`.

`result` structure (from `optcore`, see the OR README §4):
```
status, template, method, solver_backend, model_version, objective_value, objective_label (profit|total_cost|units_delivered), objective_sense (max|min), solve_time_ms,
financials{revenue, production_cost, material_purchase_cost, transport_cost, shortage_penalty, cash_spent, profit, budget, budget_used_pct},
production_plan[{product, machine, quantity}], material_usage[{material, consumed, from_stock, purchased, purchase_limit}],
shipments[{product, region, quantity, demand, unmet}], utilization[{machine, used_hours, capacity_hours, pct}],
constraint_checks[{name, lhs, op, rhs, ok, slack}], binding_constraints[], warnings[], diagnostics{summary[], hint, elastic}
```

---

## 8. Data model

PostgreSQL tables (Alembic migrations in `backend/alembic/versions`, ERD in `backend/seed/erd.dbml`). `factory_sites` carries
`industry` (`perfume` | `steel` | `custom`, migration `a1b2c3d4e5f6`):

```
factory_sites ─┬─ products ──────┬─ production_routes (product_id, machine_id, time_per_unit, cost_per_unit)
               ├─ machines ──────┘                 └─ bill_of_materials (product_id, material_id, qty_per_unit)
               ├─ raw_materials ─────────────────────┘
               ├─ delivery_regions ──┐
               │                     └─ customer_orders (product_id, region_id, quantity, price, ship_cost)
               ├─ shared_resources (code, name, unit, capacity, cost_per_unit)
               │        └─ resource_usage (product_id, resource_id, qty_per_unit)
               ├─ inventory_balances (item_type, item_id, quantity)
               ├─ budgets (horizon, amount)
               ├─ optimization_runs (template, model_version, status, created_at)
               │     ├─ optimization_inputs  (payload JSONB  = exact optimizer input + _meta)
               │     └─ optimization_results (solver_status, objective_value, result JSONB, solve_time_ms)
               └─ assistant_sessions (message, extracted JSONB, confirmed_params JSONB)
```

All ids are UUIDs. Codes (`P1`, `M1`, …) are what users see and what the optimizer uses; the API resolves codes to
ids on save and back to codes when building the payload.

---

## 9. Optimization engine

Full details: [`optimization-core/README.md`](optimization-core/README.md) and
[`docs/formulation.md`](optimization-core/docs/formulation.md). In short:

* **Decision variables**: `x[p,m]` units of product *p* on machine *m* (integer), `q[k]` purchased quantity of
  material *k*, `s[p,r]` units shipped to region *r*, `u[p,r]` unmet demand (when shortage is allowed).
* **Four decision templates on the same constraint set** (`optcore.TEMPLATES`):

  | template | objective | default demand policy | answers |
  |---|---|---|---|
  | `maximize_profit_v1` | max revenue − conversion − materials − transport − shortage penalty | shortage_allowed | the most profitable plan |
  | `minimize_cost_v1` | min conversion + materials + transport (+ penalty) | must_fulfil | the cheapest way to serve demand |
  | `maximize_output_v1` | max Σ units delivered (ties → lower cost) | shortage_allowed | how much can be delivered at all |
  | `meet_demand_v1` | min cost with demand forced to be met | must_fulfil | **can** all demand be met within budget? (`INFEASIBLE` = no, with reasons) |
* **Constraints**: machine hours ≤ capacity · **shared resource used ≤ capacity (labour h, MWh, melt-shop tons, tank litres…)** ·
  material used ≤ stock + purchased · purchased ≤ supplier limit · shipped ≤ produced (+ product stock) ·
  shipped + unmet = demand (or shipped = demand under `must_fulfil`) · shipped ≤ transport capacity ·
  total spend (conversion + materials + resources + transport) ≤ budget · non-negativity / integrality.
* **No double counting**: route `cost_per_unit` is conversion cost only; materials are priced once through BOM × purchases.
* **Solver**: OR-Tools linear solver wrapper (CBC/SCIP) with a time limit; statuses `OPTIMAL`, `FEASIBLE`, `TIME_LIMIT`,
  `INFEASIBLE`, `UNBOUNDED`, `ERROR`.
* **Baseline**: greedy margin-ordered heuristic with route-swap local search (`method="baseline"`) — the fair
  "before" for the baseline-vs-optimized comparison. Also used as a labelled fallback when OR-Tools is missing.
* **Independent validation**: every result is re-checked constraint by constraint from the raw numbers
  (`constraint_checks`), binding constraints are reported, and infeasible models get an aggregate + elastic
  (phase-1) diagnosis in plain words.
* **Sensitivity**: LP-relaxation shadow prices and parameter sweeps via the CLI (`python -m optcore sensitivity|sweep`).

---

## 10. AI assistant design

Two assistants share one rule — **extract, never solve, never invent**:

### 10a. Factory Setup from conversation (`app/ai/factory_draft.py`, `services/setup_service.py`)
The owner of *any* production business describes it in free text. Gemini (prompt in `SYSTEM_PROMPT`, strict JSON shape, `temperature 0`)
or the offline parser returns a `FactoryDraft`; the backend `merge`s it into the session's current draft, computes
`completeness()` → precise bilingual questions (e.g. *"Oud on mixing: how many hours per unit?"*) and the list of assumptions
(stock not stated → 0, no region → `MAIN`, minutes → hours…). The UI shows the nine tables live with the missing cells in orange;
the owner can answer in chat, answer the question form, or edit cells. `commit` validates every row with the same schemas as the
import, writes the tables parents-first, and runs the first optimization with the template the owner asked for.
Offline parser coverage: products with demand & price, machines with hours, materials with price/limit/stock, routes
("X on <machine> 6 minutes cost 4"), BOM ("X needs 0.08 litre alcohol"), **shared resources** ("Resources: electricity 2200 MWh cost 2400,
melt shop 3000 ton, labour 9000 hours cost 45") and their usage ("Rebar 12 uses 0.62 MWh electricity"), budget, currency, horizon, goal,
demand policy — in English and Arabic phrasings, extended by the industry glossary (`mill`/`درفلة`, `ton`/`طن`, `filling line`/`تعبئة`…).
With an industry workspace every question also carries `hint_en`/`hint_ar` (a suggestion, never a default) and `completeness()` returns
`warnings` for values outside the industry's typical range. Free-form prose beyond that needs Gemini (which receives the same
industry context as `INDUSTRY_CONTEXT`).

### 10b. Decision parameters on existing data (`app/ai/extraction.py`, `services/assistant_service.py`)
Module `backend/app/ai/` (Person 3) + `offline_extractor.py` + `services/assistant_service.py`.

```
manager message ─► extract_business_request()  (Gemini, prompt v1, JSON schema enforced)   ─┐
                   or extract_offline()         (regex/keyword rules, same schema)           ├─► ExtractionResult
                                                                                             ┘
 ExtractionResult = {template: maximize_profit_v1|unknown, language, fields{…}, missing_fields[],
                     clarification_questions[{field, question_ar, question_en}], requires_user_confirmation: true}
                 ─► payload_builder.fill_from_factory_data(): fields already present in the tables → source "uploaded_file";
                    horizon/objective defaults → source "assumption"; missing tables → missing_entities[]
                 ─► stored in assistant_sessions; returned with can_confirm + bilingual reply
 /assistant/answer  → manager values become source "user" (confirmed)
 /assistant/confirm → overrides (budget, demand_policy…) + factory tables → exact payload frozen in confirmed_params
 /optimization-runs {confirmed_input_id} → solve the frozen payload (input_source = ai_assistant)
```

Required fields for `maximize_profit_v1`: objective, horizon, budget, machine_count, machine_capacity_hours,
material_stock, demand, prices, bom. Table-backed ones are never asked from the AI — the UI points to the right table.
Engine selection: `AI_MODE` (§5). Gemini errors, timeouts and rate limits raise `AIUnavailableError` → HTTP 503 and the
UI offers Guided Setup. Prompts are versioned (`prompts.py`, `prompt_version="v1"`).

---

## 11. Frontend

Next.js 14 (App Router), React 18, TypeScript, Tailwind, `@tanstack/react-query`, Recharts. RTL/LTR switch via the
language toggle (`lib/i18n.tsx`). All API calls live in `lib/api/client.ts`; response types in `lib/api/types.ts`.

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
npm run build && npm start      # production (standalone output, used by the Dockerfile)
npx playwright install chromium && npm run test:e2e   # needs backend + seeded factory running
```

Components: `Tour.tsx` (first-run tour + `PageHelp`), `IndustryPanel.tsx` (business model panel), `DraftTables.tsx` (editable draft incl.
resources), `States.tsx` (loading / empty / error with `request_id`), `StatusBadge.tsx`, `SourceBadge.tsx`, `Card.tsx`, `LangToggle.tsx`,
`Icon.tsx` (16 px SVG line icons, one per industry — the UI contains no emoji).
Hook `lib/useIndustry.ts` resolves the factory industry profile once and is used by the dashboard, data, guided and assistant pages.

Rules the UI follows: never compute or invent optimization numbers; always show `source` of a value; the run button is
disabled until every row is confirmed; infeasible runs show the backend's diagnosis verbatim; heuristic-fallback
results carry a visible warning.

---

## 12. Tests and quality gates

| Layer | Command | What it proves |
|---|---|---|
| Optimization core | `cd optimization-core && python -m pytest -q` | 11 tests: schema, shared resources, MIP optimality on small cases, heuristic ≤ MIP, validator catches violations, infeasibility diagnosis, sensitivity |
| Backend glue (no DB) | `cd backend && python tests/test_glue.py` (or `pytest tests/test_glue.py`) | DB rows → payload → solve → compare → export; offline extractor; assistant flow |
| Conversational setup + templates + auth | `cd backend && python -m pytest tests/test_setup_flow.py -q` | perfume factory described in chat (EN + AR) → tables → solved plan; all four templates; commit refuses incomplete drafts; token guard |
| Industry workspaces | `cd backend && python -m pytest tests/test_industries.py -q` | catalogue + profiles; steel example binds on the melt shop and `meet_demand` names MELT + SCRAP; perfume example uses the whole concentrate shipment; steel conversation with glossary (`mill`), resources, hints, free-text follow-ups → committed & solved; Arabic perfume conversation + price-range warning; optional resources question declined |
| Backend HTTP (SQLite) | `cd backend && python -m pytest tests/test_api.py -q` | 10 end-to-end API tests: factory, invalid rows all-or-nothing, schema/delete, import preview+save, summary/payload, guided run + what-if + infeasible + compare + export, AI extract→confirm→run, demo-data, legacy contract |
| Frontend | `npm run build` (type-check) · `npm run test:e2e` | compiles; Playwright: workspace → review → confirm → results → scenarios, and the tour |

Suggested CI order: core → glue → api → frontend build.

---

## 13. Deployment & operations

* **Database**: PostgreSQL 16. Apply migrations with `alembic upgrade head` (the Docker entrypoint does it). Back up
  `optimization_inputs` / `optimization_results` — they are the audit trail of every decision.
* **Processes**: `uvicorn app.main:app --workers N --proxy-headers` behind a reverse proxy (nginx / Caddy / cloud LB)
  terminating TLS. Solves are CPU-bound and bounded by `SOLVER_TIME_LIMIT`; size `WEB_CONCURRENCY` ≈ CPU cores.
* **Frontend**: `next build` standalone server (`node server.js`) or any static host that can run Node; set
  `NEXT_PUBLIC_API_URL` at build time.
* **Secrets**: only `GEMINI_API_KEY` and the DB password; never commit `.env`.
* **Health**: `GET /health` (DB type, OR-Tools, AI mode). Alert if `ortools_available` is false in production.
* **Logs**: uvicorn access logs; unexpected exceptions are returned as `INTERNAL_ERROR` with a `request_id` (shown in
  the UI error box) — grep that id in the logs.
* **Scaling**: stateless API (sessions are in the DB) → horizontal scaling is fine; long solves can be moved to a
  background worker later (the `status: RUNNING` + polling path already exists in the UI).

---

## 14. Repository layout

```
.
├── README.md                      ← this file
├── docker-compose.yml  .env.example  .dockerignore  .gitignore
├── backend/
│   ├── Dockerfile  docker-entrypoint.sh  requirements.txt  .env.example  alembic.ini
│   ├── alembic/versions/          PostgreSQL migrations
│   ├── app/
│   │   ├── main.py                FastAPI app, CORS, health, table auto-create (SQLite)
│   │   ├── core/{config,errors}.py
│   │   ├── db/{session,types}.py  engine/session; portable UUID/JSONB
│   │   ├── models/                factory, planning, runs, assistant
│   │   ├── schemas/               factory, factory_data (row rules), runs, assistant
│   │   ├── services/              data_service, import_service, payload_builder, run_tools,
│   │   │                          assistant_service, optimization_service, demo_data
│   │   ├── ai/                    schemas, prompts, gemini_client, extraction, errors, offline_extractor
│   │   └── api/v1/                factories, factory_data, imports, assistant, optimization_runs
│   ├── seed/seed_sample_factory.py  (+ erd.dbml)
│   └── tests/test_glue.py  tests/test_api.py
├── optimization-core/             optcore package: README, docs/formulation.md, src/optcore/*, tests, examples
├── frontend/                      Next.js app: app/, components/, lib/, tests/ (Playwright), Dockerfile
├── sample-data/                   import_ready/*.csv (backend format), v1 + v1_infeasible (optimizer format),
│                                  generate_synthetic.py, make_import_ready.py, data_dictionary.md
└── docs/contracts/                JSON Schemas (optimizer input/output, AI extraction)
```

---

## 15. Who built what & integration history

| Member | Delivered | Where |
|---|---|---|
| **Person 1 — OR & Optimization** | `optcore` 1.2.0: MILP (OR-Tools, four decision templates), heuristic baseline, independent validator, infeasibility diagnostics, sensitivity, CLI, 10 tests, formulation doc | `optimization-core/` |
| **Person 2 — Backend & Database** | FastAPI project, SQLAlchemy models, Alembic migrations, row validation with code→id resolution (all-or-nothing), CSV/XLSX import, error envelope, seed, ERD | `backend/` |
| **Person 3 — AI Integration** | Gemini client, prompts (AR/EN), `ExtractionResult` schema, required-field logic, clarification questions, error types | `backend/app/ai/` |
| **Person 4 — Frontend** | Next.js app: all screens, i18n AR/EN, react-query data layer, Playwright flow | `frontend/` |
| **Person 5 — Data & QA** | dataset definition / synthetic data, data dictionary, test plan | `sample-data/`, tests |

Integration work done to make the three technical parts one product (documented so the next person can follow):

1. Replaced the backend's mock solver and mock extractor with the real `optcore` and the real `app/ai` module;
   added `offline_extractor.py` so the product runs without a Gemini key.
2. Added the pure glue layer (`payload_builder`, `run_tools`, `assistant_service`) and rewrote
   `optimization_service` around snapshot → solve → persist; runs now resolve input from an AI session, an explicit
   payload or the factory tables, with what-if `overrides`.
3. Extended the API: factory `summary` / `payload` / `demo-data`, data `schema` / delete / clear, import
   `template` / `replace`, assistant `answer` / `confirm`, run list / export / compare; `RunCreate` accepts the first
   frontend's nested `payload` form as well as top-level fields.
4. Made storage portable (SQLite dev mode via `app/db/types.py`, auto-create tables) while keeping PostgreSQL +
   Alembic unchanged for production; fixed `requirements.txt` (was UTF-16) and added `ortools`, `google-genai`.
5. Frontend: fixed the factory id mismatch (`id` vs `factory_id`), wired the AI session into Review & Confirm,
   added the onboarding tour, page help boxes, start-here checklist, demo-data button, row delete, CSV templates,
   infeasibility explanation, production `standalone` build; Playwright tests updated.
6. Production packaging: Dockerfiles, compose with PostgreSQL, entrypoint with migrations and idempotent seeding.
7. **v1.3 — "works for any business"**: Factory Setup from conversation (`app/ai/factory_draft.py`, `setup_service.py`,
   `/assistant/setup*`, editable draft tables in the UI); all four decision templates implemented in `optcore` 1.2
   (objective switch in the MIP, template-aware heuristic ordering, `objective_label/sense` in results); `unit` on
   products and materials (migration `f1a2b3c4d5e6`); optional `API_TOKEN` auth + `/login`; Guided/Review/Results
   wired to templates; tests `tests/test_setup_flow.py`.
8. **v1.4 — industry workspaces**: `backend/app/industries/{perfume,steel}.py` profiles + `GET /industries*`; `industry` on
   `factory_sites` (migration `a1b2c3d4e5f6`) and in `POST /factories`; **shared resources** in `optcore` 1.3 (`resources`,
   `resource_usage`, constraint `resource[g]`, resource cost, `resource_use` output, validator/diagnostics/heuristic) with the
   two new tables `shared_resources` / `resource_usage`; industry-aware intake (glossary in prompt + offline parser, hints per
   question, range warnings, optional *resources* question, free-text follow-ups); frontend landing = choose industry,
   `IndustryPanel`, industry labels in Factory Data / Guided / Assistant, resources in draft tables and results; per-industry
   example datasets (`sample-data/industries/`); tests `tests/test_industries.py` + `test_resources_constraint_and_cost`.
9. **v1.4.2 — seeding fix (Ahmed Salama)**: the v1.4 drop had `SharedResource` / `ResourceUsage` mapped twice in
   `app/models/planning.py` (and the matching Pydantic rows / `ENTITIES` entries twice), so SQLAlchemy raised
   *"Table 'shared_resources' is already defined for this MetaData instance"* on import and `python -m seed.seed_sample_factory`
   died before inserting anything. Each definition now exists exactly once; the seed script accepts an optional industry
   (`steel` | `perfume`); all 40 tests, the OpenAPI document and the three seed modes were re-run. Frontend: every emoji
   replaced by SVG line icons (`components/Icon.tsx`); the API/DB status line was removed from the landing page.

Team decisions recorded in code: shortage penalty default **15 per unmet unit** (shown as an assumption, editable);
material stock comes from the `inventory` table; one planning period per run; auth = single shared token.

---

## 16. Known limitations & roadmap

* Two industry workspaces (perfume, steel). *Custom industry* is shown on the landing page but disabled: a custom workspace would need
  its own glossary/hints; the conversational intake already works for any business through `POST /factories {industry: "custom"}` (API) and
  the generic tables.
* Industry "typical ranges" are Egyptian-market orders of magnitude (2025) used only for warnings and suggestions — review them for other markets.
* Four decision templates, one planning period each; a *multi-objective* or *multi-period* model is not included.
* Single planning period (one week); no setup times, sequencing or multi-period inventory.
* Authentication is a single shared token (`API_TOKEN`), not per-user accounts / roles / multi-tenant isolation.
* The offline extractors are rule-based (see §10a for what they parse) — the product is meant to run with `GEMINI_API_KEY`
  for truly free-form descriptions; offline mode keeps demos and CI working without a key.
* Solves run inside the request; for very large models move them to a worker and use the existing `RUNNING` polling.
* Demand table has no per-line shortage penalty column (global override instead); extend `DemandRow` + a migration if
  needed — `payload_builder` already reads `shortage_penalty` per row when present.

---

## 17. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| UI says "Cannot reach the backend" | API not running or `NEXT_PUBLIC_API_URL` wrong; check `curl localhost:8000/health` |
| `/health` → `"ortools_available": false`, results say *heuristic fallback* | `pip install ortools` in the backend venv (or rebuild the image) |
| 422 "Factory data incomplete: bom, demand" | fill the missing tables (Dashboard shows them) or press *Load demo data* |
| Save returns `inserted: 0` with `unknown code 'X'` | the referenced product/machine/material/region code does not exist yet — insert parents first |
| Import preview error `row 0 · column not found` | rename the header in your file; download the template for the exact names |
| AI returns 503 `AI_UNAVAILABLE` | `AI_MODE=gemini` without a working key/network; set `AI_MODE=auto` or `offline`, or fix `GEMINI_API_KEY` |
| Run is `DONE` but `INFEASIBLE` | not a bug — read the diagnosis on the results page; try `shortage_allowed`, more capacity/budget |
| `alembic upgrade head` fails on SQLite | migrations target PostgreSQL; SQLite mode creates tables automatically — do not run Alembic there |
| CORS error in the browser | add the UI origin to `CORS_ORIGINS` |
| Playwright test fails at the first click | seed the demo factory first (`python -m seed.seed_sample_factory`) |
