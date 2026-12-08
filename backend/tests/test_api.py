"""End-to-end API test on a throw-away SQLite database (needs: pip install -r requirements.txt).

Run:  cd backend && python -m pytest tests/test_api.py -q
Flow: create factory -> manual data entry (valid + invalid) -> import preview -> summary/payload
      -> Guided run -> what-if run -> compare -> export -> AI extract/answer/confirm -> run from session.
"""
import os, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DATABASE_URL"] = "sqlite:///./test_api.db"
os.environ["AI_MODE"] = "offline"
for f in ("test_api.db",):
    try: os.remove(f)
    except FileNotFoundError: pass

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from seed.seed_sample_factory import DATA  # noqa: E402

client = TestClient(app)
API = "/api/v1"


@pytest.fixture(scope="module")
def factory_id():
    r = client.post(f"{API}/factories", json={"name": "Test factory", "currency": "EGP"})
    assert r.status_code == 201, r.text
    fid = r.json()["factory_id"]
    for entity, rows in DATA:
        r = client.post(f"{API}/factories/{fid}/data", json={"entity_type": entity, "rows": rows})
        assert r.status_code == 200, (entity, r.text)
        assert r.json()["inserted"] == len(rows)
    return fid


def test_health():
    r = client.get("/health"); assert r.status_code == 200
    assert "ortools_available" in r.json()["optimizer"] and r.json()["ai"]["mode"] == "offline"


def test_invalid_rows_are_rejected_all_or_nothing(factory_id):
    bad = [{"code": "M9", "name": "Bad", "capacity_hours": -1}, {"code": "M8", "name": "Good", "capacity_hours": 5}]
    r = client.post(f"{API}/factories/{factory_id}/data", json={"entity_type": "machines", "rows": bad})
    assert r.status_code == 200                                # row errors are data, not a transport error
    body = r.json(); assert body["inserted"] == 0 and body["errors"][0]["row"] == 1 and body["errors"][0]["field"] == "capacity_hours"
    codes = {m["code"] for m in client.get(f"{API}/factories/{factory_id}/data/machines").json()}
    assert "M8" not in codes                                   # nothing inserted
    r = client.post(f"{API}/factories/{factory_id}/data", json={"entity_type": "bom", "rows": [{"product_code": "P1", "material_code": "NOPE", "qty_per_unit": 1}]})
    assert r.json()["inserted"] == 0 and "unknown code" in r.json()["errors"][0]["issue"]


def test_schema_and_delete_row(factory_id):
    sch = client.get(f"{API}/factories/{factory_id}/data/schema").json()
    assert "machines" in sch and any(f["name"] == "capacity_hours" for f in sch["machines"]["fields"])
    r = client.post(f"{API}/factories/{factory_id}/data", json={"entity_type": "regions", "rows": [{"code": "RX", "name": "Temp", "transport_capacity": 1}]})
    assert r.status_code == 200
    rx = next(x for x in client.get(f"{API}/factories/{factory_id}/data/regions").json() if x["code"] == "RX")
    assert client.delete(f"{API}/factories/{factory_id}/data/regions/{rx['id']}").status_code == 204


def test_import_preview_and_template(factory_id):
    t = client.get(f"{API}/import/template/machines"); assert t.text.startswith("code,name,capacity_hours")
    csv = "code,name,capacity_hours\nM7,Press,12\nM6,Oven,-3\n"
    r = client.post(f"{API}/import/preview", files={"file": ("m.csv", csv, "text/csv")}, data={"entity_type": "machines"})
    assert r.status_code == 200 and any(e["row"] == 2 for e in r.json()["errors"])
    r = client.post(f"{API}/import/save", files={"file": ("m.csv", "code,name,capacity_hours\nM7,Press,12\n", "text/csv")},
                    data={"entity_type": "machines", "factory_id": factory_id})
    assert r.status_code == 200 and r.json()["inserted"] == 1
    r = client.post(f"{API}/factories/{factory_id}/data", json={"entity_type": "routes", "rows": [{"product_code": "P1", "machine_code": "M7", "time_per_unit": 1, "cost_per_unit": 1}]})
    assert r.status_code == 200


def test_summary_and_payload(factory_id):
    s = client.get(f"{API}/factories/{factory_id}/summary").json()
    assert s["complete"] is True and s["entity_counts"]["products"] == 3
    p = client.get(f"{API}/factories/{factory_id}/payload").json()
    assert p["payload"]["budget"] == 500000 and p["model_preview"]


def test_guided_run_whatif_compare_export(factory_id):
    r = client.post(f"{API}/optimization-runs", json={"factory_id": factory_id})
    assert r.status_code == 422                                # not confirmed
    r = client.post(f"{API}/optimization-runs", json={"factory_id": factory_id, "confirmed": True, "scenario_name": "Base"})
    assert r.status_code == 201, r.text
    base = r.json(); assert base["status"] == "DONE" and base["result"]["status"] in ("OPTIMAL", "FEASIBLE")
    assert base["result"]["is_mock"] is False and all(c["ok"] for c in base["result"]["constraint_checks"])
    r = client.post(f"{API}/optimization-runs", json={"factory_id": factory_id, "confirmed": True, "scenario_name": "Tight budget",
                                                      "overrides": {"budget": 1500}})
    tight = r.json(); assert tight["input"]["budget"] == 1500 and tight["result"]["financials"]["cash_spent"] <= 1500 + 1e-6
    g = client.get(f"{API}/optimization-runs/{base['run_id']}"); assert g.status_code == 200 and g.json()["run_id"] == base["run_id"]
    lst = client.get(f"{API}/factories/{factory_id}/optimization-runs").json()["runs"]; assert len(lst) >= 2
    c = client.post(f"{API}/scenarios/compare", json={"run_ids": [base["run_id"], tight["run_id"]]}).json()
    assert len(c["metrics"]) == 2 and c["deltas_vs_first"][0]["profit"] is not None
    e = client.post(f"{API}/optimization-runs/{base['run_id']}/export", json={"format": "csv"})
    assert e.status_code == 200 and "PRODUCTION_PLAN" in e.text
    r = client.post(f"{API}/optimization-runs", json={"factory_id": factory_id, "confirmed": True, "scenario_name": "Impossible",
                                                      "overrides": {"demand_policy": "must_fulfil", "machine_capacity": {"M1": 0.1, "M2": 0.1, "M3": 0.1, "M7": 0.1}}})
    assert r.status_code == 201 and r.json()["solver_status"] == "INFEASIBLE"


def test_assistant_flow(factory_id):
    r = client.post(f"{API}/assistant/extract", json={"factory_id": factory_id, "message": "عايز أعظم الربح الأسبوع ده بميزانية 200 ألف جنيه"})
    assert r.status_code == 200, r.text
    s = r.json(); assert s["template"] == "maximize_profit_v1" and s["fields"]["budget"]["value"] == 200000 and s["state"] == "ready"
    r = client.post(f"{API}/assistant/confirm", json={"session_id": s["session_id"]})
    assert r.status_code == 200, r.text
    conf = r.json(); assert conf["payload"]["budget"] == 200000
    r = client.post(f"{API}/optimization-runs", json={"factory_id": factory_id, "confirmed_input_id": conf["confirmed_input_id"], "scenario_name": "AI"})
    assert r.status_code == 201, r.text
    assert r.json()["input_source"] == "ai_assistant" and r.json()["input"]["budget"] == 200000
    # unknown request -> cannot confirm
    r = client.post(f"{API}/assistant/extract", json={"factory_id": factory_id, "message": "hello"})
    assert r.json()["state"] == "clarifying"
    assert client.post(f"{API}/assistant/confirm", json={"session_id": r.json()["session_id"]}).status_code in (200, 422)


def test_demo_data_endpoint():
    fid = client.post(f"{API}/factories", json={"name": "Empty", "currency": "EGP"}).json()["factory_id"]
    s = client.get(f"{API}/factories/{fid}/summary").json(); assert s["complete"] is False and s["next_step"] == "data"
    r = client.post(f"{API}/factories/{fid}/demo-data"); assert r.status_code == 201 and r.json()["inserted"]["demand"] == 3
    assert client.post(f"{API}/factories/{fid}/demo-data").status_code == 409
    assert client.post(f"{API}/factories/{fid}/demo-data?replace=true").status_code == 201
    s = client.get(f"{API}/factories/{fid}/summary").json(); assert s["complete"] is True and s["next_step"] == "review"
    r = client.post(f"{API}/optimization-runs", json={"factory_id": fid, "confirmed": True, "scenario_name": "demo"})
    assert r.status_code == 201 and r.json()["solver_status"] in ("OPTIMAL", "FEASIBLE")


def test_404_format():
    r = client.get(f"{API}/factories/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_legacy_frontend_contract(factory_id):
    """First frontend version: scenario_name/method/overrides inside payload, bare list via ?factory_id=."""
    r = client.post(f"{API}/optimization-runs", json={"factory_id": factory_id, "confirmed": True,
                                                      "payload": {"scenario_name": "Legacy", "method": "baseline", "overrides": {"shortage_penalty": 15}}})
    assert r.status_code == 201, r.text
    body = r.json(); assert body["scenario_name"] == "Legacy" and body["status"] == "DONE"
    assert body["input"]["demand"][0]["shortage_penalty"] == 15
    lst = client.get(f"{API}/optimization-runs?factory_id={factory_id}").json()
    assert isinstance(lst, list) and lst[0]["run_id"] == body["run_id"] and "label" in lst[0] and "total_cost" in lst[0]
    f = client.get(f"{API}/factories/{factory_id}").json(); assert f["id"] == f["factory_id"]
    s = client.get(f"{API}/factories/{factory_id}/summary").json(); assert s["next_step"] in ("scenarios", "explore")
    c = client.post(f"{API}/scenarios/compare", json={"run_ids": [lst[0]["run_id"], lst[1]["run_id"]]}).json()
    assert c["deltas"][0]["total_cost"] is not None or c["deltas"][0]["profit"] is not None
