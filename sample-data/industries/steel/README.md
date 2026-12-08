# Steel & iron factory — example dataset (SYNTHETIC)

SYNTHETIC example: a mini-mill with 3 rolling lines, a 3,000 t/week melt shop and a 2,200 MWh electricity contract. Contracts total 4,300 t (4,000 t of them need melting) with 80 M EGP cash — the plan must drop or shift tonnage.

These CSVs are exactly what `POST /api/v1/factories/{id}/demo-data` loads for a `steel` workspace, provided here so the
**Import File** screen can be demonstrated too. Upload order (parents first):
products → machines → materials → regions → resources → routes → bom → resource_usage → inventory → demand → budget.

Units: tons for products, weekly capacities, prices and costs in EGP.
The numbers are orders of magnitude of the Egyptian market (2025) chosen so that the industry's real limits bind
(melt shop + electricity + scrap); they are not data from a real plant.
