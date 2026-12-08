# Wireframe v1.4 — Industry workspaces

Text wireframes of every screen as implemented in `frontend/` (v1.4). Navy sidebar / cyan accents as before.
`[ ]` = button, `( )` = radio/card, `▭` = input, `…` = list. Arabic and English are both supported on every screen.

---

## 0. Landing — *Choose your industry*  (`/`)

```
┌──────────────────────────────┬──────────────────────────────────────────────────────────────┐
│  [AR/EN]                     │  1 · Choose your industry                                     │
│  Industrial Planning &       │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐           │
│  Optimization System         │  │ 🧴 Perfume    │ │ 🏭 Steel &    │ │ 🛠️ Custom      │           │
│                              │  │ factory       │ │ iron factory │ │ industry      │           │
│  Industry-ready workspaces:  │  │ tagline…     │ │ tagline…     │ │ (coming later)│           │
│  understand the business,    │  │ ❓ problem 1  │ │ ❓ problem 1  │ │   disabled    │           │
│  ask only what it needs,     │  │ ❓ problem 2  │ │ ❓ problem 2  │ │               │           │
│  solve the real weekly plan. │  └──────────────┘ └──────────────┘ └──────────────┘           │
│                              │                                                              │
│  How it works 1 2 3 4        │  2 · Name the workspace — Steel & iron factory                │
│                              │  ▭ e.g. Steel & iron factory — Cairo      [Open workspace →] │
│  API v1.4 · DB · OR-Tools ✓  │  Period: week · currency: EGP · inside: business model,      │
│  · AI gemini                 │  tables in your words, ready example, trade-aware assistant  │
│                              │                                                              │
│  Decision support only.      │  Or open an existing workspace                               │
│  The assistant extracts,     │  🏭 Helwan rolling mill        STEEL    EGP                    │
│  asks, suggests — never      │  🧴 Nile Fragrances            PERFUME  EGP                    │
│  invents, never solves.      │                                                              │
└──────────────────────────────┴──────────────────────────────────────────────────────────────┘
```
API: `GET /industries` (cards), `POST /factories {name, currency, industry}`, `GET /factories`.

---

## 1. Dashboard (`/f/{id}`) — workspace header + business model panel

```
┌ sidebar ──────────┐ ┌────────────────────────────────────────────────────────────────────────┐
│ Factory: Helwan…  │ │ 🏭 Dashboard — Steel & iron factory                                     │
│ [STEEL workspace] │ │ ? What is this page?                                                    │
│ 1 Dashboard       │ │ ┌─ Business model ──────────────────────────────────────────────────┐  │
│ 2 Factory Data    │ │ │ 🏭 Steel & iron factory — ready workspace                          │  │
│ 3 Import File     │ │ │ tagline · description                                              │  │
│ 4 AI Assistant    │ │ │ (Real problems we solve) (How we model your plant) (Limits) (Decisions)│
│ 5 Guided Setup    │ │ │ ❓ Melt shop pours 3,000 t but contracts total 4,300 t — drop what?│  │
│ 6 Review & Confirm│ │ │ ❓ Scrap +8 % — roll purchased billets for angles?                 │  │
│ 7 Scenarios       │ │ │ ❓ Electricity capped at 2,200 MWh — rebar or wire rod per MWh?    │  │
│                   │ │ └────────────────────────────────────────────────────────────────────┘  │
│ 🧭 Take the tour   │ │ ┌─ Start here ──────────────────────────────────────────────────────┐  │
│ [AR/EN]           │ │ │ ① Describe plant to assistant  ② Review & first run  ③ Scenario ④ │  │
│ Switch factory    │ │ │ Missing tables: …   [Load the steel example (documented synthetic)]│  │
└───────────────────┘ │ │ SYNTHETIC example: 3 rolling lines, 3,000 t melt shop, 2,200 MWh…│  │
                      │ └────────────────────────────────────────────────────────────────────┘  │
                      │ [Last run status] [Expected profit] [Budget used] [Data completeness]   │
                      │ ┌ Quick actions ┐ ┌ Machine & resource utilization — last run ────────┐ │
                      │ │ AI assistant  │ │ RM1  ████████░░ 82%        (light blue = machines) │ │
                      │ │ Guided setup  │ │ MELT ██████████ 100% ◄ orange = fully used         │ │
                      │ │ Import        │ │ ELEC ████████░░ 83%        (navy = shared resources)│ │
                      │ └───────────────┘ └────────────────────────────────────────────────────┘ │
                      │ Recent optimization runs …                                              │
                      └─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Factory Data (`/f/{id}/data/{entity}`) — industry labels, "why this matters"

```
Factory Data — Rolling lines (machines)
[Steel products (tons)] [Rolling lines] [Scrap, billets, alloys & consumables] [Delivery zones & trucking]
[Melt shop, energy & labour limits] [Which mill rolls which product] [Charge mix per ton (BOM)]
[Resource use per ton] [Stock on hand · optional] [Contracts & orders (tons)] [Weekly cash budget]   ⬇ CSV template  Import file
┌ generic help for the table ──────────────────────────────────────────────────────────────┐
┌ Why this table matters for a Steel & iron factory: The mills are where tons per hour are decided…
│  capacity_hours — Rolling hours available per week (e.g. 120 for 3 shifts × 5 days minus changeovers)
└──────────────────────────────────────────────────────────────────────────────────────────┘
table of rows … [Delete]            Add a row: ▭ code ▭ name ▭ capacity_hours  [Save]
```

---

## 4. AI Assistant — *Build my factory* (`/f/{id}/assistant`)

```
┌ Conversation · gemini ───────────────────────┐ ┌ What I understood — review and edit any number ─────────────┐
│ Describe your steel & iron factory in your   │ │ products:3 machines:3 materials:3 resources:3 resource_usage:3│
│ own words. The assistant knows the trade     │ │ bom:3 routes:1 demand:3 budget:1  [Best product mix for profit]│
│ vocabulary (furnace/EAF, rolling mill, scrap…)│ │ Budget ▭80,000,000  Currency ▭EGP  Horizon ▭week  Policy ▭    │
│ • Products are finished steel grades in TONS │ │ ▾ Products (3)        ▾ Machines (3)      ▸ Materials (3)     │
│ • Machines = the ROLLING LINES …             │ │ ▸ Regions (1) 1 missing                                        │
│ • Melt shop, electricity, gas, labour = …    │ │ ▸ Routes (1) · ▸ BOM (3) · ▸ Demand (3)                        │
│ [Fill an example (steel & iron factory)]     │ │ ▾ Shared resources (labour, energy, melt shop, tanks…) (3)     │
│                                              │ │   ELECTRIC electricity MWh 2200 2400 · MELTSHOP … · LABOUR …   │
│ ▌owner message…                              │ │ ▸ Resource use per unit (3)                                    │
│ Understood so far: 3 product(s), 3 machine(s)│ │ ⚠ Warnings (value left unchanged — please check):              │
│ …, 3 shared resource(s), budget 80,000,000.  │ │   REBAR12: 38.5 — Steel sells for tens of thousands EGP/ton…   │
│ I still need 5 item(s)…                      │ │ ▸ Assumptions (4) — please check                               │
│ First question: Rebar 16: which machine …    │ │ [Save table edits] [Save to factory & run optimization]        │
│ Suggestion: Hours per ton = 1 ÷ tons/hour…   │ │ The assistant only extracts. No number is guessed…             │
│ ┌ 5 item(s) missing (+1 optional) ─────────┐ │ └───────────────────────────────────────────────────────────────┘
│ │ Rebar 16: which machine makes it, hours… │ │
│ │ 💡 Hours per ton = 1 ÷ tons/hour; 25 t/h →│ │
│ │ ▭ write the sentence here or add the row │ │
│ │ [OPTIONAL] Besides the machines, do you  │ │
│ │ have weekly limits such as: Melt shop…?  │ │
│ │ 💡 'melt shop 3000 ton, electricity 2200…'│ │
│ │ ▭ e.g. electricity 2200 MWh cost 2400 [No limits]│
│ │ Region Main market: max tons/week?       │ │
│ │ 💡 Tons/week you can truck… e.g. 2000    │ │
│ │ ▭                     [Submit answers]   │ │
│ └──────────────────────────────────────────┘ │
│ ▭ Type here…                        [Send]   │
└──────────────────────────────────────────────┘
```
Rules shown on screen: suggestions are never applied; warnings never change a value; orange cells are questions.

---

## 5. Guided Setup — decisions ranked for the industry

```
What do you want to decide this period?      Ranked by how often a steel & iron factory needs them:
(◉) 1. Best product mix for profit (Maximize Profit)          ( ) 2. Can we deliver every contract this week? (Meet Demand)
    Rebar Ø12 vs Ø16 vs wire rod: which tons earn most per MWh…    Contract penalties are heavy. Answers yes/no and shows which limit breaks…
( ) 3. Cheapest way to produce the committed tons             ( ) 4. Maximum tons out of the plant
Required inputs: ● Steel products ● Rolling lines ● Which mill rolls… ● Scrap… ● Charge mix ● Contracts ● Delivery zones ● Budget ○ Melt shop limits (optional)
```

---

## 7. Results — shared resources next to machines

```
Optimization Results — From conversation   [OPTIMAL]                                  ⬇ Export CSV  [Compare]
Decision: Maximize Profit · Profit (maximized): 51,164,720 EGP
[Revenue] [Total cost (incl. resources)] [Profit] [Budget used %]
┌ Production plan (tons) product × mill ┐ ┌ Materials & procurement ─────────────────┐
│ … utilization chart                   │ │ … cost breakdown: Production|Materials|Resources|Transport|Penalty │
┌ Shared resources (labour / energy / melt shop / tanks) ───────────────────────────────┐
│ MELT   3,000 ton / 3,000 ton   100% ◄   0        ELEC  1,832 MWh / 2,200 MWh  83%  4,396,800 │
│ LABOUR 5,720 h / 9,000 h        64%  257,400     GAS   4,200 / 30,000         14%  756,000   │
│ 100% = this resource is what limits the plan.                                               │
┌ Shipments by region ┐ ┌ Constraint checks (independent validator): … resource[MELT] (binding) ✓ … ┐
```

---

## Custom industry (deferred)

Card is rendered disabled with "coming later". A custom workspace can still be created through the API
(`industry: "custom"`): it gets the generic labels, no hints/warnings, the furniture demo dataset, and the same
conversational intake. The planned UI for it: a short questionnaire (product unit, what the lines are, which shared
limits exist) that generates a profile like `industries/steel.py`.
