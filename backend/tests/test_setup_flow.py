"""End-to-end: a perfume factory owner describes the business in a chat -> tables are built -> plan is solved.
Also covers all four decision templates and the optional API token. Runs on SQLite via TestClient.

    cd backend && python -m pytest tests/test_setup_flow.py -q
"""
import os, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DATABASE_URL"] = "sqlite:///./test_setup.db"
os.environ["AI_MODE"] = "offline"
try: os.remove("test_setup.db")
except FileNotFoundError: pass

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
API = "/api/v1"

PERFUME_EN = ("I run a perfume factory. Machines: mixing 40 hours, bottling 30 hours. "
              "Products: Oud 500 bottles at 300 EGP, Rose 300 bottles at 200, Musk 250 bottles at 180. "
              "Materials: alcohol 50 per litre max 1000 stock 200, oud oil 900 per litre max 50, rose oil 400 per litre max 80, bottles 5 per piece max 5000. "
              "Oud needs 0.08 litre alcohol. Oud needs 0.01 litre oud oil. Oud needs 1 piece bottles. "
              "Rose needs 0.08 litre alcohol. Rose needs 0.02 litre rose oil. Rose needs 1 piece bottles. "
              "Musk needs 0.09 litre alcohol. Musk needs 1 piece bottles. "
              "Oud on mixing 6 minutes cost 4. Oud on bottling 3 minutes cost 2. Rose on mixing 5 minutes cost 4. Rose on bottling 3 minutes cost 2. "
              "Musk on mixing 5 minutes cost 3. Musk on bottling 3 minutes cost 2. Budget 150k EGP. I want maximum profit.")


def _factory(name="Perfume Co"):
    return client.post(f"{API}/factories", json={"name": name, "currency": "EGP"}).json()["factory_id"]


def test_templates_endpoint():
    t = client.get(f"{API}/assistant/templates").json()
    assert {x["id"] for x in t} == {"maximize_profit_v1", "minimize_cost_v1", "maximize_output_v1", "meet_demand_v1"}


def test_perfume_factory_from_conversation_english():
    fid = _factory()
    r = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": PERFUME_EN})
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["kind"] == "setup" and v["counts"]["products"] == 3 and v["counts"]["machines"] == 2 and v["counts"]["materials"] == 4
    assert v["counts"]["routes"] == 6 and v["counts"]["bom"] == 8 and v["counts"]["demand"] == 3
    assert v["draft"]["template"] == "maximize_profit_v1" and v["draft"]["budget"] == 150000
    # only honest open question: transport capacity of the auto-created region
    assert v["missing_count"] == 1 and v["questions"][0]["path"] == "regions.MAIN.transport_capacity"
    assert v["can_commit"] is False
    # answer it in the same session
    r = client.post(f"{API}/assistant/setup/{v['session_id']}/answer", json={"answers": {"regions.MAIN.transport_capacity": 100000}})
    v = r.json(); assert v["missing_count"] == 0 and v["can_commit"] is True and v["row_errors"] == []
    # owner edits a number directly in the table (bottling capacity 30 -> 35)
    d = v["draft"]; [m for m in d["machines"] if m["code"] == "BOTTLING"][0]["capacity_hours"] = 35
    v = client.put(f"{API}/assistant/setup/{v['session_id']}/draft", json={"draft": d}).json()
    assert [m for m in v["draft"]["machines"] if m["code"] == "BOTTLING"][0]["capacity_hours"] == 35
    # commit -> nine tables written -> first run solved
    r = client.post(f"{API}/assistant/setup/{v['session_id']}/commit")
    assert r.status_code == 200, r.text
    out = r.json(); assert out["inserted"]["products"] == 3 and out["inserted"]["bom"] == 8 and out["inserted"]["inventory"] == 1
    run = out["run"]; assert run["status"] == "DONE" and run["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert run["template"] == "maximize_profit_v1" and run["result"]["financials"]["profit"] > 0
    assert all(c["ok"] for c in run["result"]["constraint_checks"])
    # the factory tables are real now: summary complete, payload buildable, units preserved
    s = client.get(f"{API}/factories/{fid}/summary").json(); assert s["complete"] is True and s["entity_counts"]["routes"] == 6
    prods = client.get(f"{API}/factories/{fid}/data/products").json(); assert {p["unit"] for p in prods} == {"bottles"}
    # a follow-up message in a NEW session updates the factory (demand change) without losing the rest
    r = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": "Products: Oud 800 bottles at 320 EGP. Budget 200k EGP. I want maximum profit."})
    v2 = r.json(); assert v2["counts"]["products"] == 1  # new session only knows what was said -> commit with replace=false merges later
    # all four decision templates run on the committed factory
    for t in ("maximize_profit_v1", "minimize_cost_v1", "maximize_output_v1", "meet_demand_v1"):
        r = client.post(f"{API}/optimization-runs", json={"factory_id": fid, "confirmed": True, "template": t, "scenario_name": t})
        assert r.status_code == 201, r.text
        body = r.json(); assert body["template"] == t and body["status"] == "DONE"
        lbl = body["result"]["objective_label"]
        assert lbl == {"maximize_profit_v1": "profit", "minimize_cost_v1": "total_cost", "maximize_output_v1": "units_delivered", "meet_demand_v1": "total_cost"}[t]
        if t == "minimize_cost_v1":
            assert body["input"]["demand_policy"] == "must_fulfil"           # default for cost templates
    runs = client.get(f"{API}/optimization-runs?factory_id={fid}").json(); assert len(runs) >= 5 and "objective_label" in runs[0]


def test_perfume_factory_arabic_questions():
    fid = _factory("مصنع عطور")
    msg = "عندي مصنع عطور. ماكينات: خلط 40 ساعة، تعبئة 30 ساعة. منتجات: عود 500 زجاجة بسعر 300 جنيه، ورد 300 زجاجة بسعر 200. خامات: كحول 50 لليتر حد أقصى 1000. ميزانية 100 ألف جنيه. عايز أعلى ربح."
    v = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": msg}).json()
    assert v["language"] == "ar" and v["counts"]["products"] == 2 and v["counts"]["machines"] == 2 and v["draft"]["budget"] == 100000
    assert v["draft"]["materials"][0]["unit"] == "litre"
    paths = {q["path"] for q in v["questions"]}
    assert "routes.P1" in paths and "bom.P1" in paths and "regions.MAIN.transport_capacity" in paths
    assert all(q["question_ar"] for q in v["questions"]) and "أول سؤال" in v["reply"]
    assert client.post(f"{API}/assistant/setup/{v['session_id']}/commit").status_code == 422   # cannot commit with open questions


def test_commit_refuses_incomplete_and_never_invents():
    fid = _factory("Bakery")
    v = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": "I have a bakery with one oven and I want the lowest cost."}).json()
    assert v["draft"]["template"] == "minimize_cost_v1" and v["can_commit"] is False
    assert any(q["field"] == "products" for q in v["questions"]) and v["draft"]["budget"] is None


def test_api_token_guard():
    from app.core.config import settings
    settings.API_TOKEN = "secret-123"
    from app.main import create_app
    guarded = TestClient(create_app())
    try:
        assert guarded.get(f"{API}/factories").status_code == 401
        assert guarded.get("/health").status_code == 200
        assert guarded.get(f"{API}/factories", headers={"Authorization": "Bearer secret-123"}).status_code == 200
    finally:
        settings.API_TOKEN = ""
