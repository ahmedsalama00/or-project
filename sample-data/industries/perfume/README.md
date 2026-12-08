# Perfume factory — example dataset (SYNTHETIC)

SYNTHETIC example: two filling lines, a 120 kg concentrate shipment, a 3,000 L alcohol permit and 1,500 L of tank volume. The order book needs ≈ 140 kg of concentrate and ≈ 1,555 L of juice — the plan must choose which SKUs get the concentrate.

These CSVs are exactly what `POST /api/v1/factories/{id}/demo-data` loads for a `perfume` workspace, provided here so the
**Import File** screen can be demonstrated too. Upload order (parents first):
products → machines → materials → regions → resources → routes → bom → resource_usage → inventory → demand → budget.

Units: bottles for products, weekly capacities, prices and costs in EGP.
The numbers are orders of magnitude of the Egyptian market (2025) chosen so that the industry's real limits bind
(concentrate shipment + tank volume); they are not data from a real plant.
