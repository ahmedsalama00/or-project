"""Industry workspaces: catalogue, profile, steel + perfume demo data with shared resources, solved runs, and the
industry-aware conversation (glossary, hints, resources question, sanity warnings). Runs on SQLite via TestClient.

    cd backend && python -m pytest tests/test_industries.py -q
"""
import os, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DATABASE_URL"] = "sqlite:///./test_industries.db"
os.environ["AI_MODE"] = "offline"
try: os.remove("test_industries.db")
except FileNotFoundError: pass

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app import industries  # noqa: E402

client = TestClient(app)
API = "/api/v1"


def _factory(industry, name=None):
    r = client.post(f"{API}/factories", json={"name": name or f"{industry} test", "currency": "EGP", "industry": industry})
    assert r.status_code == 201, r.text
    assert r.json()["industry"] == industry
    return r.json()["factory_id"]


def test_catalogue_and_profiles():
    cards = client.get(f"{API}/industries").json()
    ids = [c["id"] for c in cards]
    assert ids == ["perfume", "steel", "custom"]
    assert cards[-1]["available"] is False and cards[0]["available"] is True
    for pid in ("perfume", "steel"):
        p = client.get(f"{API}/industries/{pid}").json()
        for key in ("description", "how_we_model", "entities", "constraints", "objectives", "real_problems", "example_prompts", "suggestions", "recommended_resources", "demo_story"):
            assert key in p, key
        assert "demo" not in p                                   # raw dataset is not part of the public profile
        assert {o["template"] for o in p["objectives"]} == {"maximize_profit_v1", "minimize_cost_v1", "maximize_output_v1", "meet_demand_v1"}
        assert all("resource_usage" in p["entities"] and p["entities"]["resources"]["required"] for _ in [0])
    assert client.post(f"{API}/factories", json={"name": "x", "industry": "textile"}).status_code == 422
    assert client.get(f"{API}/industries/textile").status_code == 404


def _demo_and_run(pid, template, policy):
    fid = _factory(pid)
    r = client.post(f"{API}/factories/{fid}/demo-data")
    assert r.status_code == 201, r.text
    ins = r.json()["inserted"]
    assert ins["resources"] >= 4 and ins["resource_usage"] >= 12 and r.json()["industry"] == pid
    payload = client.get(f"{API}/factories/{fid}/payload").json()["payload"]
    assert len(payload["resources"]) == ins["resources"] and len(payload["resource_usage"]) == ins["resource_usage"]
    r = client.post(f"{API}/optimization-runs", json={"factory_id": fid, "confirmed": True, "template": template, "overrides": {"demand_policy": policy}})
    assert r.status_code in (200, 201), r.text
    run = client.get(f"{API}/optimization-runs/{r.json()['run_id']}").json()
    return fid, run


def test_steel_demo_binds_on_melt_shop():
    fid, run = _demo_and_run("steel", "maximize_profit_v1", "shortage_allowed")
    res = run["result"]
    assert run["status"] == "DONE" and res["status"] in ("OPTIMAL", "FEASIBLE")
    melt = next(r for r in res["resource_use"] if r["resource"] == "MELT")
    assert melt["pct"] > 99.0                                   # the melt shop is the binding limit of the example
    assert res["financials"]["resource_cost"] > 0                # electricity / labour / gas are paid
    assert all(c["ok"] for c in res["constraint_checks"])
    assert any(c["name"] == "resource[ELEC]" for c in res["constraint_checks"])
    # all contracts cannot be met: melt shop + scrap limit
    r = client.post(f"{API}/optimization-runs", json={"factory_id": fid, "confirmed": True, "template": "meet_demand_v1", "overrides": {"demand_policy": "must_fulfil"}})
    run2 = client.get(f"{API}/optimization-runs/{r.json()['run_id']}").json()
    assert run2["result"]["status"] == "INFEASIBLE"
    summary = " ".join(run2["result"]["diagnostics"]["summary"])
    assert "resource[MELT]" in summary and "SCRAP" in summary


def test_perfume_demo_binds_on_concentrate():
    fid, run = _demo_and_run("perfume", "maximize_profit_v1", "shortage_allowed")
    res = run["result"]
    assert run["status"] == "DONE" and all(c["ok"] for c in res["constraint_checks"])
    conc = next(c for c in res["constraint_checks"] if c["name"] == "purchase[CONC]")
    assert abs(conc["slack"]) < 1e-6                             # the whole concentrate shipment is used
    tank = next(r for r in res["resource_use"] if r["resource"] == "TANK")
    assert 0 < tank["pct"] <= 100
    # resources table is a normal entity: list / schema / import template
    rows = client.get(f"{API}/factories/{fid}/data/resources").json()
    assert len(rows) == 4 and {r["code"] for r in rows} == {"TANK", "LABOUR", "PACKH", "QC"}
    assert "resources" in client.get(f"{API}/factories/{fid}/data/schema").json()


def test_steel_conversation_with_glossary_hints_and_resources():
    fid = _factory("steel")
    p = industries.get("steel")
    r = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": p["example_prompts"]["en"]})
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["industry"] == "steel" and v["state"] == "clarifying"
    d = v["draft"]
    assert {m["name"] for m in d["machines"]} == {"bar mill 1", "bar mill 2", "wire rod mill"}        # 'mill' understood as a machine
    assert {x["unit"] for x in d["products"]} == {"ton"}
    assert {g["name"]: g["unit"] for g in d["resources"]} == {"electricity": "MWh", "melt shop": "ton", "labour": "h"}
    assert any(u["resource_code"] == "ELECTRIC" and u["qty_per_unit"] == 0.62 for u in d["resource_usage"])
    assert d["budget"] == 80_000_000 and d["template"] == "maximize_profit_v1"
    # every open question carries an industry hint, and the reply shows it as a suggestion
    assert v["questions"] and all(q.get("hint_en") for q in v["questions"])
    assert "Suggestion:" in v["reply"]
    sid = v["session_id"]
    # answer the remaining questions in free text (routes + BOM of the other products, transport)
    msg = ("Rebar 16 on bar mill 2 0.04 hours cost 360. Wire rod on wire rod mill 0.05 hours cost 420. "
           "Rebar 16 needs 1.09 ton scrap. Rebar 16 needs 11 kg ferroalloys. Wire rod needs 1.12 ton scrap. Wire rod needs 14 kg ferroalloys. "
           "Rebar 16 uses 0.6 MWh electricity. Rebar 16 uses 1 ton melt shop. Wire rod uses 0.68 MWh electricity. Wire rod uses 1 ton melt shop.")
    v = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "session_id": sid, "message": msg}).json()
    paths = [q["path"] for q in v["questions"]]
    assert paths == ["regions.MAIN.transport_capacity"], paths
    v = client.post(f"{API}/assistant/setup/{sid}/answer", json={"answers": {"regions.MAIN.transport_capacity": 5000}}).json()
    assert v["state"] == "ready" and v["can_commit"], v["questions"]
    out = client.post(f"{API}/assistant/setup/{sid}/commit?replace=true&run=true").json()
    assert out["ok"] and out["inserted"]["resources"] == 3 and out["inserted"]["resource_usage"] == 7
    res = out["run"]["result"]
    assert res["status"] in ("OPTIMAL", "FEASIBLE") and all(c["ok"] for c in res["constraint_checks"])
    assert any(r["resource"] == "MELTSHOP" for r in res["resource_use"])


def test_perfume_conversation_arabic_and_sanity_warning():
    fid = _factory("perfume")
    p = industries.get("perfume")
    v = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": p["example_prompts"]["ar"]}).json()
    d = v["draft"]
    assert v["language"] == "ar" and len(d["products"]) == 3 and len(d["machines"]) == 2
    assert {g["unit"] for g in d["resources"]} == {"litre", "h"}
    assert any(k["name"] == "كحول" and k["unit"] == "litre" for k in d["materials"])      # "95 للتر" understood
    assert "اقتراح:" in v["reply"]
    # a price typed per carton instead of per bottle -> warning, value untouched
    v = client.post(f"{API}/assistant/setup/{v['session_id']}/answer", json={"answers": {"demand.P1.MAIN.price": 62000}}).json()
    assert v["warnings"] and v["warnings"][0]["field"] == "price" and v["warnings"][0]["value"] == 62000
    assert next(x for x in v["draft"]["demand"] if x["product_code"] == "P1")["price"] == 62000


def test_resources_question_is_optional_and_can_be_declined():
    fid = _factory("perfume")
    msg = ("Machines: filling 40 hours. Products: Musk 500 bottles at 250. Materials: alcohol 90 per litre max 1000. "
           "Musk needs 0.09 litre alcohol. Musk on filling 0.002 hours cost 3. Budget 300k EGP. I want maximum profit.")
    v = client.post(f"{API}/assistant/setup", json={"factory_id": fid, "message": msg}).json()
    opt = [q for q in v["questions"] if q.get("optional")]
    assert len(opt) == 1 and opt[0]["path"] == "resources" and "tank" in opt[0]["question_en"].lower()
    assert v["missing_count"] == 1 and v["optional_count"] == 1        # only transport is really missing
    sid = v["session_id"]
    v = client.post(f"{API}/assistant/setup/{sid}/answer", json={"answers": {"regions.MAIN.transport_capacity": 10000, "resources": "no limits"}}).json()
    assert v["state"] == "ready" and v["draft"]["resources_declined"] is True and not v["questions"]
    assert any("no labour/energy/tank limits" in a for a in v["assumptions"])
