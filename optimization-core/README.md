# optimization-core (`optcore`)

Deterministic optimization engine for the Industrial Planning & Optimization System.
Owner: **Person 1 — OR & Optimization Engineer**.

Given validated factory data for one planning horizon (products, machines, raw materials, BOM, demand, prices,
transport, budget), the package builds a Mixed-Integer Linear Program, solves it with **Google OR-Tools**, verifies
the answer with an **independent validator**, and returns an explainable plan: production per machine, purchases,
shipments, financials, utilization, binding constraints, and — when there is no feasible plan — a diagnosis of
which limits must be relaxed and by how much.

It is a pure Python library with no dependency on FastAPI, the database or the frontend. The backend calls one
function: `solve_optimization(payload) -> OptimizationResult`.

---

## Contents

1. [What is implemented (OR methods)](#1-what-is-implemented)
2. [Package layout](#2-package-layout)
3. [Install & run standalone](#3-install--run-standalone)
4. [The contract: input / output](#4-the-contract)
5. [How the backend integrates it](#5-integration-with-the-backend)
6. [Testing](#6-testing)
7. [Reading the results (for the report and slides)](#7-reading-the-results)
8. [How to extend the model](#8-extending-the-model)
9. [Design decisions & limitations](#9-design-decisions--limitations)
11. [Shared resources (model 1.3.0)](#11-shared-resources-model-130)
10. [Hand-off checklist](#10-hand-off-checklist)

---

## 1. What is implemented

| # | Method | Module | What it does | OR technique |
|---|---|---|---|---|
| 1 | **Exact MILP** | `mip.py` | Builds the model of [`docs/formulation.md`](docs/formulation.md) and solves it with OR-Tools (`pywraplp`, SCIP backend, CBC fallback). Maps solver status to `OPTIMAL / FEASIBLE / TIME_LIMIT / INFEASIBLE / UNBOUNDED / ERROR` and reports the MIP gap when optimality is not proven. | Mixed-Integer Linear Programming, branch-and-bound (SCIP) |
| 2 | **Independent validator** | `validator.py` | Re-evaluates every constraint from the plan's plain numbers (no solver objects), lists slack per constraint, flags binding constraints, and re-computes profit to compare with the solver objective. Catches modelling bugs the solver cannot see. | Solution verification |
| 3 | **Baseline heuristic** | `heuristic.py` | Greedy constructive heuristic ordered by unit contribution margin, followed by a route-swap local-improvement pass. Used as the fair "what a planner would do" baseline and as a labelled fallback when OR-Tools is absent. | Greedy construction + local search |
| 4 | **Infeasibility diagnosis** | `diagnostics.py` | (a) Aggregate necessary-condition checks (hours, material, transport, cash lower bounds vs limits). (b) **Elastic model**: adds a slack to every limit, keeps demand hard, minimises weighted total violation → "capacity[M2] needs +37.5 h, budget needs +120,000 EGP". | Phase-1 / elastic programming |
| 5 | **Sensitivity analysis** | `sensitivity.py` | Solves the LP relaxation (GLOP) and reports **shadow prices** (dual values) of capacity, material, transport and budget constraints and reduced costs of purchase limits → ranks which bottleneck to relax first. Plus `scenario_sweep()` for what-if curves (e.g. profit vs budget). | LP duality, parametric analysis |
| 6 | **Contracts** | `schemas.py` | Pydantic models for input/output with referential checks (a BOM line cannot reference an unknown product, no duplicate routes, non-negative data). JSON Schema is exported from these models. | — |

Everything downstream (financials, utilization, material usage) is derived once, in `solution.py`, from the plan,
so the MILP, the heuristic and the validator all report numbers computed by the same arithmetic.

### Decision templates (v1.2)

All four templates share the **same constraint set** (capacity, material balance, procurement, product balance, demand,
transport, budget, domains) and differ only in the objective and the default demand policy. `payload["template"]` selects one;
the result carries `objective_label` and `objective_sense` so the UI can label the headline number correctly.

| template | objective (MIP `_set_objective`) | heuristic ordering (`heuristic.order_pairs`) | default policy | typical question |
|---|---|---|---|---|
| `maximize_profit_v1` | max Σπ·s − Σc·x − Σw·q − Σh·s − Σρ·u | highest unit margin first; skip margin ≤ 0 when shortage allowed | shortage_allowed | "What is the most profitable plan?" |
| `minimize_cost_v1` | min Σc·x + Σw·q + Σh·s + Σρ·u | cheapest-to-serve pair first; skip a pair only if its penalty is cheaper than serving it | must_fulfil | "Cheapest way to serve my orders?" |
| `maximize_output_v1` | max Σ s − 1e-6·cash (tie-break) | fewest machine-hours per unit first | shortage_allowed | "How many units can I deliver at all?" |
| `meet_demand_v1` | same as minimize_cost with `demand_policy` **forced** to must_fulfil | same as minimize_cost | must_fulfil | "Can I meet every order within budget?" → `INFEASIBLE` + diagnosis = no |

`objective_value` is always recomputed from the plan by `Solution.objective()` (never read back from the solver), so the
validator, the heuristic and the MIP report the same number for the same plan.

---

## 2. Package layout

```
optimization-core/
├── README.md                      ← this file
├── docs/formulation.md            ← full mathematical model (sets, parameters, variables, objective, constraints)
├── pyproject.toml                 ← pip install -e .
├── requirements.txt               ← ortools, pydantic, pytest
├── src/optcore/
│   ├── __init__.py                ← public API (solve_optimization, solve_baseline, validate, diagnose, sensitivity)
│   ├── __main__.py                ← CLI:  python -m optcore solve|validate|diagnose|sensitivity|compare|sweep
│   ├── schemas.py                 ← OptimizationInput / OptimizationResult (Pydantic) — the contract
│   ├── data.py                    ← ProblemData: input → dictionaries named like the maths (cap, t, c, b, S, w, L, d, pi, h, rho, T, B)
│   ├── solution.py                ← Solution (x, s, q, u) + derivation of financials / utilization / usage
│   ├── mip.py                     ← exact MILP with OR-Tools (one _add_* method per constraint block)
│   ├── heuristic.py               ← greedy + route-swap baseline
│   ├── validator.py               ← independent constraint checks, binding set, profit re-computation
│   ├── diagnostics.py             ← aggregate checks + elastic relaxation for INFEASIBLE instances
│   └── sensitivity.py             ← LP-relaxation shadow prices, scenario sweep
├── tests/test_core.py             ← 10 tests (see §6)
└── examples/                      ← sample_input.json, sample_result.json, sample_baseline_result.json (generated)
```

Data flow:

```
payload (dict)
   └─ OptimizationInput.model_validate      schema + referential checks      (schemas.py)
       └─ ProblemData.from_input            maths-named parameter dicts      (data.py)
           ├─ solve_mip                     OR-Tools MILP                    (mip.py)        ─┐
           └─ solve_heuristic               greedy + swap                    (heuristic.py)  ─┤→ Solution (plain numbers)
                                                                                              │
               Solution.to_result            financials, utilization, usage  (solution.py)   ─┘→ OptimizationResult
               validator.attach              constraint_checks, binding, warnings
               diagnostics.diagnose          only when status == INFEASIBLE
```

---

## 3. Install & run standalone

```bash
cd optimization-core
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                        # ortools>=9.9, pydantic>=2, pytest
pip install -e .                                       # installs the package as `optcore`

# synthetic demo dataset in importer format lives in ../sample-data/import_ready (also loadable via the API)
python ../sample-data/generate_synthetic.py
python ../sample-data/generate_synthetic.py --out ../sample-data/v1_infeasible --infeasible

# solve, compare, diagnose, analyse
python -m optcore solve       ../sample-data/v1/payload.json --out examples/sample_result.json
python -m optcore compare     ../sample-data/v1/payload.json             # baseline vs optimized table
python -m optcore diagnose    ../sample-data/v1_infeasible/payload.json  # why no feasible plan
python -m optcore sensitivity ../sample-data/v1/payload.json             # shadow prices
python -m optcore sweep       ../sample-data/v1/payload.json --field budget --values 100000 300000 500000 700000
python -m optcore validate    ../sample-data/v1/payload.json examples/sample_result.json
```

The first line of every command prints `ortools available: True/False`. If it says `False`, you are running the
heuristic fallback: results are feasible and validated but **not optimal**, and `method` is reported as
`heuristic_fallback` with an explicit warning. Fix with `pip install ortools` inside the same virtual environment.

From Python:

```python
import json
from optcore import solve_optimization, solve_baseline, validate, diagnose, sensitivity

payload = json.load(open("../sample-data/v1/payload.json"))
res = solve_optimization(payload)              # OptimizationResult (Pydantic model)
print(res.status, res.method, res.financials.profit, res.binding_constraints)
for c in res.constraint_checks:
    print(c.name, c.lhs, c.op, c.rhs, "OK" if c.ok else "VIOLATED")

base = solve_baseline(payload)                 # same contract, method = baseline_greedy
print(res.financials.profit - base.financials.profit)   # the only "improvement" number you may quote

print(sensitivity(payload)["shadow_prices"])   # e.g. {"capacity[M3]": 61.2, "budget": 0.0, ...}
```

---

## 4. The contract

Formal schemas: `docs/contracts/optimization_input.schema.json` and `optimization_result.schema.json`
(generated with `python scripts/export_contracts.py` from the repo root — regenerate after any change).

### `solve_optimization(payload, method="auto") -> OptimizationResult`

| Argument | Values | Behaviour |
|---|---|---|
| `payload` | `dict` or `OptimizationInput` | validated first; a bad payload raises `pydantic.ValidationError` **before** any model is built |
| `method` | `"auto"` (default) | exact MILP; if OR-Tools is missing → heuristic + warning `heuristic_fallback` |
| | `"ortools"` | exact MILP only; `status="ERROR"` if OR-Tools is missing |
| | `"baseline"` | greedy heuristic (`method="baseline_greedy"`) |

Guarantees: pure function (no I/O, no global state); deterministic for the same payload; technical failures come
back as `status="ERROR"` + `error` message, never as an exception.

### Input (abridged — numbers illustrative)

```json
{
  "template": "maximize_profit_v1",
  "demand_policy": "shortage_allowed",      // or "must_fulfil"
  "cost_convention": "conversion_only",     // or "includes_materials"  (see docs/formulation.md)
  "integer_quantities": true,
  "time_limit_seconds": 30,
  "products":   [{"id": "A", "name": "Steel bracket", "unit": "unit"}],
  "machines":   [{"id": "M1", "capacity_hours": 160}],
  "materials":  [{"id": "K1", "stock": 500, "purchase_cost": 20, "purchase_limit": 1000, "unit": "kg"}],
  "regions":    [{"id": "CAI", "transport_capacity": 400}],
  "production": [{"product": "A", "machine": "M1", "time_per_unit": 0.5, "cost_per_unit": 30}],
  "bom":        [{"product": "A", "material": "K1", "qty_per_unit": 1.2}],
  "demand":     [{"product": "A", "region": "CAI", "quantity": 300, "price": 120, "ship_cost": 5, "shortage_penalty": 15}],
  "budget": 500000, "currency": "EGP"
}
```

### Output

```json
{
  "status": "OPTIMAL",                 // OPTIMAL | FEASIBLE | TIME_LIMIT | INFEASIBLE | UNBOUNDED | ERROR
  "method": "ortools_mip",             // ortools_mip | baseline_greedy | heuristic_fallback
  "solver_backend": "SCIP", "solve_time_ms": 12, "model_version": "1.3.0",
  "objective_value": 65900.0,
  "production_plan":  [{"product": "A", "machine": "M1", "quantity": 300}],
  "material_usage":   [{"material": "K1", "consumed": 360, "from_stock": 360, "purchased": 0, "purchase_limit": 1000}],
  "shipments":        [{"product": "A", "region": "CAI", "quantity": 300, "demand": 300, "unmet": 0}],
  "financials": {"revenue": 0, "production_cost": 0, "material_purchase_cost": 0, "transport_cost": 0,
                 "shortage_penalty": 0, "profit": 0, "cash_spent": 0, "budget": 500000, "budget_used_pct": 0},
  "utilization":      [{"machine": "M1", "used_hours": 150, "capacity_hours": 160, "pct": 93.75}],
  "constraint_checks":[{"name": "capacity[M1]", "lhs": 150, "op": "<=", "rhs": 160, "ok": true, "slack": 10}],
  "binding_constraints": ["budget", "material[K2]"],
  "warnings": [],                      // e.g. "Optimality not proven (TIME_LIMIT); relative gap 1.3%"
  "diagnostics": {},                   // INFEASIBLE: {"aggregate": [...], "elastic": {"capacity[M2]": 37.5}, "summary": [...], "hint": "..."}
  "error": null
}
```

Constraint names are stable identifiers shared by the MILP, the validator, the diagnostics and the UI:
`capacity[m]`, `material[k]`, `purchase[k]`, `balance[p]`, `demand[p,r]`, `transport[r]`, `budget`.

---

## 5. Integration with the backend (as shipped)

The backend (Person 2's FastAPI app) knows nothing about OR-Tools. The glue between the API and this package is
two small, pure, unit-tested modules on the backend side:

| File | Role |
|---|---|
| `backend/app/services/payload_builder.py` | factory tables (DB rows with ids) → the payload in §4; `completeness()`, what-if `apply_overrides()`, `model_preview()` for the Review screen |
| `backend/app/services/run_tools.py` | imports `optcore` (path fallback to `../optimization-core/src`), `validate_payload`, `solve`, `summarize`, `compare`, `export_csv` |
| `backend/app/services/optimization_service.py` | the only DB-aware part: resolve input → validate → snapshot → solve → persist |

```
POST /api/v1/optimization-runs  {factory_id, confirmed:true | confirmed_input_id, scenario_name, method, overrides}
  └─ optimization_service.create_run()
       1. payload  = payload_builder.build_payload(rows, currency, overrides)   (or the frozen AI-session payload)
       2. inp      = OptimizationInput.model_validate(payload)                  ← our schema; failure → HTTP 422 naming the field
       3. snapshot = optimization_inputs.payload  (+ _meta {scenario_name, method, source})
       4. result   = solve_optimization(payload, method)                        ← our function (auto | ortools | baseline)
       5. optimization_results.result = result.model_dump();  run.status = DONE (FAILED only on exceptions, never on INFEASIBLE)
GET  /api/v1/optimization-runs/{run_id}  → {status, solver_status, input (snapshot), result (full §4 output), ...}
POST /api/v1/scenarios/compare {run_ids}  → run_tools.compare: metrics per run + deltas vs the first
POST /api/v1/optimization-runs/{id}/export → run_tools.export_csv
```

### 5.1 Making the package importable

| Option | How | When |
|---|---|---|
| **A. Editable install** (what `backend/requirements.txt` does: `-e ../optimization-core`) | `pip install -r backend/requirements.txt` | local dev, Docker |
| B. Path fallback | `run_tools.py` prepends `../optimization-core/src` to `sys.path` when the folders sit side by side | zero-setup runs |

Verify from the backend venv: `python -c "import optcore; print(optcore.__version__, optcore.ORTOOLS_AVAILABLE)"`
→ `1.3.0 True`, then `GET /health` must report `"ortools_available": true`. If it is `false`, every run is produced by the
greedy heuristic and is labelled `method: heuristic_fallback` + a warning — install `ortools`.

### 5.2 Reproducibility check (do this on integration day)

```bash
cd optimization-core && python -m pytest -q                       # 1. package alone (10 tests)
cd ../backend && python -m seed.seed_sample_factory && uvicorn app.main:app --port 8000
curl -s localhost:8000/health                                      # 2. "ortools_available": true
curl -s -X POST localhost:8000/api/v1/optimization-runs -H "Content-Type: application/json" \
     -d '{"factory_id":"<ID>","confirmed":true,"scenario_name":"integration"}' > run.json
# 3. the stored snapshot, solved directly, must give the same objective as the API
python - <<'EOF'
import json
from optcore import solve_optimization
run = json.load(open("run.json"))
direct = solve_optimization(run["input"])
print("API:", run["result"]["objective_value"], "direct:", direct.objective_value,
      "match:", abs(run["result"]["objective_value"] - direct.objective_value) < 1e-6)
EOF
```

If the two numbers differ, the two sides run different `optcore` versions — compare `model_version` in the run.

### 5.3 Change protocol between the OR engineer and the backend engineer

| Situation | What to do |
|---|---|
| Add an input field | add it to `schemas.py` **with a default** (old payloads keep working), bump `MODEL_VERSION`, update `payload_builder.build_payload`, announce |
| Add an output field | same, and tell the frontend owner so the UI can show it |
| Backend sees `ValidationError` | it becomes HTTP 422; keep Pydantic messages specific (`"bom: unknown product ZZ"`) |
| Solve takes long | respect `time_limit_seconds`, return `TIME_LIMIT` + gap; backend may move the solve to a background task and poll `status` |
| `INFEASIBLE` | return `diagnostics.summary` (human-readable) and `diagnostics.elastic` (numbers); the UI shows them verbatim |

Rules: never import anything from `backend/` inside `optcore`; never `print` inside the library (use `warnings[]`);
never rename a constraint id or a JSON field without a version bump.

---

## 6. Testing

```bash
pytest optimization-core/tests -q          # or: python optimization-core/tests/test_core.py
```

| Test | Proves |
|---|---|
| `test_schema_rejects_unknown_references` | referential integrity is enforced before modelling |
| `test_hand_solved_instance` | the formulation is right: a 2×2 instance with a known optimum (4,640) is reproduced exactly |
| `test_pilot_dataset_feasible_and_validated` | pilot data solves, respects budget, has binding constraints |
| `test_validator_catches_tampered_plan` | the validator is genuinely independent (a corrupted plan fails, the real one passes) |
| `test_baseline_is_feasible_and_not_better_than_exact` | heuristic ≤ MILP (sanity of both) |
| `test_infeasible_must_fulfil_with_diagnostics` | status mapping + aggregate + elastic diagnosis |
| `test_zero_budget_with_shortage_allowed` | degenerate case handled without crash (all-zero plan, cash 0) |
| `test_more_budget_never_hurts` | monotonicity (relaxing a constraint cannot reduce the optimum) |
| `test_deterministic` | identical payload → identical result |
| `test_sensitivity_shape` | LP relaxation + duals available |

Tests pass both with and without OR-Tools (assertions that need the exact solver are guarded by `ORTOOLS_AVAILABLE`).
Regenerate the examples after installing OR-Tools:
`python -m optcore solve ../sample-data/v1/payload.json --out examples/sample_result.json`.

---

## 7. Reading the results

Use this when writing the report (Person 5) or the slides (Person 4).

- **`status`** — only `OPTIMAL` means proven optimal. `FEASIBLE`/`TIME_LIMIT` carry `diagnostics.relative_gap`: quote it.
- **`binding_constraints`** — the limits that actually stop profit from growing (slack = 0). This is the management
  insight: "profit is limited by material K2 and transport into Cairo, not by machine hours".
- **`sensitivity.shadow_prices`** — value of one extra unit of each binding resource (LP approximation). Rank them to
  argue investments ("+1 h on M3 is worth ≈ 61 EGP, +1 EGP of budget ≈ 0"). Do not present them as exact MILP values.
- **Baseline vs optimized** — run both methods on the *same* snapshot and report the delta from
  `python -m optcore compare` or `/scenarios/compare`. On the synthetic pilot data the gap can be small or zero when
  the instance is loosely constrained; report what you measure.
- **`diagnostics.summary`** (infeasible runs) — each line is a limit and the amount to relax; good material for the
  "what-if" slide.
- Numbers in this README's JSON snippets are illustrative; all figures in deliverables must come from actual runs with
  a stored input snapshot (run id).

---

## 8. Extending the model

Each extension is one `_add_*` method in `mip.py`, one line in `validator.check`, and a row in `docs/formulation.md`.

| Extension | Variables / constraints to add | Where |
|---|---|---|
| Finished-goods inventory | `inv_p ≥ 0`, `balance[p]: Σ_r s_pr + inv_p = Σ_m x_pm + inv0_p`, holding cost in objective | `mip._add_flow_balance`, `solution.py` |
| Minimum lot size / setup cost | binary `y_pm`, `x_pm ≤ U·y_pm`, `x_pm ≥ lot·y_pm`, `− Σ f_pm y_pm` in objective | `mip.Model.__init__`, `_set_objective` |
| Several suppliers per material | `q_ks`, `Σ_s q_ks` in `material[k]`, bound `q_ks ≤ L_ks` | `data.py`, `mip._add_material_balance` |
| Multi-period | index everything by `t`, add inventory carry-over `inv_{p,t} = inv_{p,t-1} + prod − ship` | new template `..._v2` |
| Another objective (min cost, max output) | new `_set_objective_*`, register under a new `template` id | `mip.py`, `schemas.Literal` |

Keep the old template id working; add new ones under new names so stored runs stay reproducible.

---

## 9. Design decisions & limitations

- **Why MILP and not a heuristic as the main method?** The instance sizes of a pilot factory are tiny; an exact
  solver gives a provable optimum and a gap, which is the whole point of the product (explainable, trustworthy).
- **Why an independent validator?** The solver optimises the model it is given. A wrong index or a dropped term
  produces a confident, wrong plan. Re-evaluating constraints from plain numbers is cheap insurance and also what
  QA (Person 5) uses to audit any stored run.
- **Why is the heuristic kept?** (1) a fair baseline, (2) a safe fallback, (3) a sanity bound on the MILP.
- **Cost convention** is explicit (`conversion_only` recommended) to avoid double-counting material cost.
- **Budget** is a cash constraint on outflows; revenue is not netted (conservative). Documented in `formulation.md`.
- Limitations of v1: single period, deterministic data, no setups/sequencing, one supplier and one transport mode,
  shadow prices are LP approximations. See `docs/formulation.md`.

---

## 10. Hand-off checklist

- [ ] `pip install -e optimization-core` works in a clean venv; `python -m optcore solve …` prints `ortools available: True`.
- [ ] `pytest optimization-core/tests -q` → 10 passed.
- [ ] `docs/contracts/*.schema.json` regenerated and committed (`python scripts/export_contracts.py`).
- [ ] `examples/sample_result.json` produced by the real MILP (`method = ortools_mip`), not the fallback.
- [ ] Integration test in §5.3 passes (API objective == direct objective).
- [ ] `docs/formulation.md` matches the code (constraint names, cost convention, demand policy).
- [ ] Baseline-vs-optimized table and sensitivity output delivered to Person 5 (report) and Person 4 (slides) with run ids.

## 11. Shared resources (model 1.3.0)

Besides machine hours, real plants are limited by things consumed *per unit produced* regardless of which machine made it:
labour hours, electricity (MWh), natural gas, liquid-steel tons of a melt shop, maceration tank litres, QC lab hours.

**Input** (both optional; a model without them is identical to 1.2.0):

```json
"resources":      [{"id": "ELEC", "name": "Electricity", "unit": "MWh", "capacity": 2200, "cost_per_unit": 2400}],
"resource_usage": [{"product": "REBAR12", "resource": "ELEC", "qty_per_unit": 0.62}]
```

**Constraint** — for every resource *g*:  `resource[g]:  Σ_p  usage[p,g] · Σ_m x[p,m]  ≤  capacity[g]`

**Cost** — `Σ_g cost_per_unit[g] · used[g]` is added to cash (budget constraint) and to the objective of every template
(it is a conversion-type cost: subtracted in `maximize_profit_v1`, minimised in `minimize_cost_v1` / `meet_demand_v1`,
used as the tie-breaker in `maximize_output_v1`). The heuristic baseline respects the same limits and prices the same cost
into its margins. **No double counting**: a resource is either priced here *or* inside the route `cost_per_unit`, never both —
set `cost_per_unit: 0` on the resource if the route cost already includes it.

**Output** — `resource_use: [{resource, unit, used, capacity, pct, cost}]`, `financials.resource_cost`, one validator row
`resource[g]` per resource, binding detection, and infeasibility diagnostics of the form
`resource[MELT]: 4000.0 ton needed > 3000 available`. Sensitivity (LP relaxation) reports a shadow price per resource —
e.g. the value of one more MWh or one more litre of tank volume.

**Industry mapping used by the application** (`backend/app/industries`): steel → machines = rolling mills, resources =
melt shop (ton), electricity (MWh), gas (MMBtu), labour (h); perfume → machines = filling lines, resources = tank volume (litre),
labour (h), packaging line (h), QC (h). The mathematics does not change between industries.
