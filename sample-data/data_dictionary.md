# Data dictionary — sample-data/v1 (SYNTHETIC — not real factory data)

All files are CSV with a first comment line (`# Synthetic …`) that the importer skips. One planning horizon = **1 week**. Currency = **EGP**.

| file | field | type | unit | required | description | model parameter |
|---|---|---|---|---|---|---|
| products.csv | product_id | text | — | yes | unique product code | P |
| products.csv | name | text | — | yes | product name | — |
| products.csv | unit | text ∈ {unit, kg, box, litre} | — | no | selling unit | — |
| machines.csv | machine_id | text | — | yes | unique machine code | M |
| machines.csv | capacity_hours | float > 0 | hours / week | yes | available hours in the planning horizon | capacity[m] |
| production_routes.csv | product_id, machine_id | text | — | yes | which product can run on which machine | (p,m) |
| production_routes.csv | time_per_unit | float > 0 | hours / unit | yes | machine time per unit | time[p,m] |
| production_routes.csv | cost_per_unit | float ≥ 0 | EGP / unit | yes | **conversion cost only** (labour, energy, machine) — materials excluded (`cost_convention = conversion_only`) | prod_cost[p,m] |
| raw_materials.csv | material_id | text | — | yes | unique material code | K |
| raw_materials.csv | unit | text ∈ {kg, unit, litre, m} | — | no | material unit | — |
| raw_materials.csv | stock | float ≥ 0 | material unit | no (default 0) | on-hand stock at start of week | stock[k] |
| raw_materials.csv | purchase_cost | float ≥ 0 | EGP / material unit | yes | purchase price | purchase_cost[k] |
| raw_materials.csv | purchase_limit | float ≥ 0 | material unit / week | no (default 0) | supplier limit for the week | purchase_limit[k] |
| bom.csv | product_id, material_id | text | — | yes | bill of materials pair | (p,k) |
| bom.csv | qty_per_unit | float ≥ 0 | material unit / product unit | yes | material needed per product unit | bom[p,k] |
| regions.csv | region_id | text | — | yes | delivery region code | R |
| regions.csv | transport_capacity | float ≥ 0 | units / week | yes | max units shippable to the region | transport_capacity[r] |
| demand.csv | product_id, region_id | text | — | yes | demand pair | (p,r) |
| demand.csv | quantity | float ≥ 0 | units | yes | weekly demand | demand[p,r] |
| demand.csv | price | float ≥ 0 | EGP / unit | yes | selling price in that region | price[p,r] |
| demand.csv | ship_cost | float ≥ 0 | EGP / unit | no | shipping cost per unit | ship_cost[p,r] |
| demand.csv | shortage_penalty | float ≥ 0 | EGP / unmet unit | no | penalty when `demand_policy = shortage_allowed` | penalty[p,r] |
| budget.csv | budget | float ≥ 0 | EGP / week | yes | operating cash budget (production + purchases + transport) | budget |

## Assumptions (synthetic generator — `generate_synthetic.py`, seed 42)
- A1: 3 products × 3 machines × 3 materials × 2 regions is enough for a one-week pilot.
- A2: machine capacity 120–160 h/week (one shift, 5–6 days).
- A3: conversion cost 6–42 EGP/unit, prices 60–150 EGP/unit, material prices 12–35 EGP/kg.
- A4: shortage penalties 8–20 EGP/unit; transport capacity 200–400 units/region/week.
- A5: `v1_infeasible/` multiplies demand ×6 and sets `must_fulfil` to produce an INFEASIBLE case.

## Quality checks performed by the importer (backend/app/services/import_service.py)
required fields · numeric ranges (≥ 0, time > 0) · allowed units · referential integrity (product/machine/material/region ids) · duplicate keys. Rows with errors are **never** imported.
