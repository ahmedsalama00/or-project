# Mathematical formulation — `maximize_profit_v1`

Single-period (one planning horizon, e.g. one week) integrated **production – procurement – distribution** model, solved as a Mixed-Integer Linear Program (MILP).

## Sets
| Symbol | Meaning | JSON field |
|---|---|---|
| `P` | products | `products[].id` |
| `M` | machines | `machines[].id` |
| `K` | raw materials | `materials[].id` |
| `R` | delivery regions | `regions[].id` |
| `A ⊆ P×M` | feasible production routes (product p can be made on machine m) | `production[]` |
| `D ⊆ P×R` | demand pairs (product p is demanded in region r) | `demand[]` |

## Parameters
| Symbol | Unit | Meaning | JSON field |
|---|---|---|---|
| `cap_m` | hours | available machine hours in the horizon | `machines[].capacity_hours` |
| `t_pm` | hours/unit | processing time of p on m | `production[].time_per_unit` |
| `c_pm` | EGP/unit | **conversion** cost of p on m (labour, energy, machine) | `production[].cost_per_unit` |
| `b_pk` | kg/unit | bill of materials: material k per unit of p | `bom[].qty_per_unit` |
| `S_k` | kg | opening stock of material k | `materials[].stock` |
| `w_k` | EGP/kg | purchase price of k | `materials[].purchase_cost` |
| `L_k` | kg | supplier limit for k in the horizon | `materials[].purchase_limit` |
| `d_pr` | units | demand of p in r | `demand[].quantity` |
| `π_pr` | EGP/unit | selling price of p in r | `demand[].price` |
| `h_pr` | EGP/unit | shipping cost per unit of p to r | `demand[].ship_cost` |
| `ρ_pr` | EGP/unit | shortage penalty (only if shortages allowed) | `demand[].shortage_penalty` |
| `T_r` | units | transport capacity into region r | `regions[].transport_capacity` |
| `B` | EGP | operating cash budget | `budget` |

## Decision variables
| Variable | Domain | Meaning |
|---|---|---|
| `x_pm` | ℤ≥0 (ℝ≥0 if `integer_quantities=false`) | units of p produced on m, (p,m) ∈ A |
| `s_pr` | ℤ≥0 | units of p shipped to r, (p,r) ∈ D |
| `q_k` | ℝ≥0 | kg of material k purchased |
| `u_pr` | ℝ≥0 | unmet demand of p in r — **only when `demand_policy = shortage_allowed`** |

## Objective — maximize contribution
```
max  Σ_(p,r)∈D π_pr s_pr                 revenue
   − Σ_(p,m)∈A c_pm x_pm                 conversion cost
   − Σ_k w_k q_k                         material purchases      [omitted if cost_convention = includes_materials]
   − Σ_(p,r)∈D h_pr s_pr                 transport
   − Σ_(p,r)∈D ρ_pr u_pr                 shortage penalty        [only if shortage_allowed]
```

## Constraints
| Name in code | Constraint | For |
|---|---|---|
| `capacity[m]` | `Σ_p t_pm x_pm ≤ cap_m` | each m ∈ M |
| `material[k]` | `Σ_p b_pk Σ_m x_pm ≤ S_k + q_k` | each k ∈ K |
| `purchase[k]` | `q_k ≤ L_k` | each k ∈ K (variable bound) |
| `balance[p]` | `Σ_r s_pr ≤ Σ_m x_pm` | each p ∈ P |
| `demand[p,r]` | `s_pr + u_pr = d_pr` (shortage allowed) **or** `s_pr = d_pr` (must fulfil) | each (p,r) ∈ D |
| `transport[r]` | `Σ_p s_pr ≤ T_r` | each r ∈ R |
| `budget` | `Σ c_pm x_pm + Σ w_k q_k + Σ h_pr s_pr ≤ B` | once |

### Notes
- Revenue is earned on **shipped** units, so the model never produces what it cannot sell (no finished-goods inventory variable in v1).
- `balance[p]` is an inequality: over-production is allowed but never profitable, so at optimality `Σ_r s_pr = Σ_m x_pm`.
- **Cost convention.** With `conversion_only` (recommended) material cost enters the objective exactly once through `q_k`. With `includes_materials`, `c_pm` already contains material cost, so purchases are *not* subtracted again from profit — but they still consume cash in `budget`.
- **Budget** is a cash constraint on the three outflows; revenue is not netted against it (the plan must be fundable before sales are collected). Change `mip.py::_add_budget` if the team decides otherwise.

## Solver status mapping
| OR-Tools `pywraplp` status | Reported `status` | Meaning for the manager |
|---|---|---|
| `OPTIMAL` | `OPTIMAL` | proven optimal (within MIP gap) |
| `FEASIBLE`, time limit not hit | `FEASIBLE` | good solution, optimality not proven |
| `FEASIBLE`, time limit hit | `TIME_LIMIT` | best solution found before the time limit |
| `INFEASIBLE` | `INFEASIBLE` | no plan satisfies all constraints → run diagnostics |
| `UNBOUNDED` | `UNBOUNDED` | modelling error (a missing limit) |
| anything else / exception | `ERROR` | technical failure |

## Size
`|A| + |D| + |K| (+|D|)` variables and `|M| + |K| + |P| + |D| + |R| + 1` rows. For the pilot data (3 products × 3 machines × 3 materials × 2 regions) that is ~25 variables / ~20 rows — SCIP solves it in milliseconds. If the factory plans in pallets or batches, scale `x`/`s` in the data rather than changing the model.

## Known limitations of v1
- One period: no inventory carry-over, no setup times, no sequencing.
- Deterministic demand and capacities.
- One supplier per material (`L_k`), one transport mode per region (`T_r`).
- No minimum lot sizes / fixed setup costs (would need binary variables).


## Shared resources (model 1.3.0)

Sets: `G` shared resources (labour, electricity, melt shop, tank volume …).
Parameters: `G_g` capacity of resource g per period; `g_pg` units of resource g consumed per unit of product p (0 if absent);
`gc_g` cost per unit of resource g.

Constraint (one per resource):

    resource[g]:   Σ_p g_pg · Σ_m x_pm  ≤  G_g          ∀ g ∈ G

Cost term added to cash and to every objective:  `Σ_g gc_g · Σ_p g_pg · Σ_m x_pm`

Budget becomes:  conversion + purchases + transport + resource cost ≤ B.
