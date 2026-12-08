"""Industry workspaces.

A profile makes the SAME optimization model (products × machines × materials × regions × shared resources)
speak the language of one industry: what each table means for that business, which fields are really needed
and why, typical ranges that help the owner answer, how the real planning problems of the industry map to
the four decision templates, a glossary for the AI intake, and a fully documented SYNTHETIC example dataset.

The profiles do not change the mathematics — see optimization-core/README.md. They change labels, hints,
questions, suggestions and the example data. Adding an industry = adding one module here.

    PROFILES          {"perfume": {...}, "steel": {...}}
    get(id)           profile dict or None
    catalogue()       landing-page cards (+ the disabled "custom" card)
    public(profile)   the JSON the frontend receives (GET /api/v1/industries/{id})
    ai_context(p)     extra text appended to the Gemini intake prompt
    hint(p, field)    bilingual hint/example for one intake question
    demo_rows(p)      [(entity, rows)] in upload order
"""
from __future__ import annotations

from . import perfume, steel

PROFILES: dict[str, dict] = {perfume.PROFILE["id"]: perfume.PROFILE, steel.PROFILE["id"]: steel.PROFILE}

CUSTOM = {
    "id": "custom", "available": False, "icon": "sliders",
    "name": {"en": "Custom industry", "ar": "صناعة مخصّصة"},
    "tagline": {"en": "Describe any other business from scratch — planned for a later version of the workspace UI.",
                "ar": "وصف أي نشاط تاني من الصفر — مخطط لإصدار لاحق من واجهة مساحات العمل."},
}


def get(industry_id: str | None) -> dict | None:
    return PROFILES.get(industry_id or "")


def catalogue() -> list[dict]:
    out = []
    for p in PROFILES.values():
        out.append({"id": p["id"], "available": True, "name": p["name"], "tagline": p["tagline"], "icon": p["icon"],
                    "planning_unit": p["planning_unit"], "currency": p["currency"],
                    "headline_problems": [x["en"] for x in p["real_problems"][:3]],
                    "headline_problems_ar": [x["ar"] for x in p["real_problems"][:3]]})
    out.append(CUSTOM)
    return out


def public(p: dict) -> dict:
    return {k: v for k, v in p.items() if k not in ("demo", "glossary_regex")} | {"available": True}


def hint(p: dict | None, field: str) -> dict:
    if not p:
        return {}
    h = p["suggestions"].get(field)
    return {"hint_en": h["en"], "hint_ar": h["ar"]} if h else {}


def ai_context(p: dict | None) -> str:
    if not p:
        return ""
    lines = [f"INDUSTRY_CONTEXT: the owner runs a {p['name']['en'].lower()}. {p['description']['en']}",
             "How this industry is mapped onto the model:"]
    lines += [f"- {x['en']}" for x in p["how_we_model"]]
    lines.append("Vocabulary (owner's word -> model entity): " + "; ".join(f"{w} -> {e}" for w, e in p["glossary"].items()))
    lines.append("Resources the owner will probably mention (create them as `resources`, usage per product unit as `resource_usage`): "
                 + ", ".join(f"{r['code']} ({r['name']}, {r['unit']})" for r in p["recommended_resources"]))
    lines.append("Typical ranges — use them ONLY to detect unit mistakes and ask back, NEVER to fill a missing value: "
                 + "; ".join(f"{k}: {v['en']}" for k, v in p["suggestions"].items() if k in ("price", "machine_capacity", "budget")))
    return "\n".join(lines)


def demo_rows(p: dict) -> list[tuple[str, list[dict]]]:
    return p["demo"]
