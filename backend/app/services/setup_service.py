"""Factory Setup from conversation — orchestration (engine choice, session state, commit to tables).

State lives in `assistant_sessions.extracted` as {"kind": "setup", "draft": FactoryDraft, "messages": [...]}.
Pure logic is in app/ai/factory_draft.py; this module only sequences it and talks to the database on commit.
"""
from __future__ import annotations
import os

from app.ai import factory_draft as fd
from app.ai.errors import AIUnavailableError

ENTITY_ORDER = ["products", "machines", "materials", "regions", "resources", "routes", "bom", "resource_usage", "inventory", "demand", "budget"]


def _mode() -> str:
    from app.services.assistant_service import _mode as m
    return m()


def extract(message: str, current: fd.FactoryDraft | None, industry: dict | None = None) -> tuple[fd.FactoryDraft, str]:
    from app import industries
    mode = _mode()
    if mode == "gemini":
        try:
            return fd.extract_draft_gemini(message, current, industry_context=industries.ai_context(industry)), "gemini"
        except AIUnavailableError:
            if os.getenv("AI_MODE", "auto") == "gemini":
                raise
            # auto mode: degrade gracefully, tell the user which engine answered
            return fd.extract_draft_offline(message, current, industry=industry), "offline(fallback)"
    return fd.extract_draft_offline(message, current, industry=industry), "offline"


def view(session, industry: dict | None = None) -> dict:
    """What the UI gets after every step: draft tables + open questions (with industry hints) + assumptions + warnings + reply."""
    ex = dict(session.extracted or {})
    draft = fd.FactoryDraft.model_validate(ex.get("draft") or {})
    comp = fd.completeness(draft, industry)
    rows = fd.to_rows(draft)
    row_errors = fd.validate_rows(rows) if comp["complete"] else []
    lang = draft.language or "en"
    return {"session_id": str(session.id), "factory_id": str(session.factory_id), "kind": "setup", "engine": ex.get("engine"),
            "state": "committed" if ex.get("committed") else ("ready" if comp["complete"] and not row_errors else "clarifying"),
            "draft": draft.model_dump(), "rows": rows, "row_errors": row_errors, "language": lang,
            "questions": comp["questions"], "missing_count": comp["missing_count"], "optional_count": comp.get("optional_count", 0),
            "assumptions": comp["assumptions"], "warnings": comp.get("warnings", []), "counts": comp["counts"], "industry": industry["id"] if industry else None,
            "can_commit": comp["complete"] and not row_errors, "reply": ex.get("reply") or fd.summary_text(draft, comp, lang),
            "messages": ex.get("messages", []), "committed_run_id": ex.get("committed_run_id")}


def _first_question(comp: dict, lang: str) -> str:
    """First open question + the industry hint as a small suggestion (never applied as a value)."""
    if not comp["questions"]:
        return ""
    q = comp["questions"][0]
    txt = ("\n\nأول سؤال: " if lang == "ar" else "\n\nFirst question: ") + (q["question_ar"] if lang == "ar" else q["question_en"])
    hint = q.get("hint_ar" if lang == "ar" else "hint_en")
    if hint:
        txt += ("\nاقتراح: " if lang == "ar" else "\nSuggestion: ") + hint
    for w in comp.get("warnings", [])[:2]:
        txt += ("\n⚠ " + w["note_ar"] if lang == "ar" else "\n⚠ " + w["note_en"]) + f" ({w['item']}: {w['value']:g}, expected {w['expected']})"
    return txt


def step_message(session, message: str, industry: dict | None = None) -> None:
    ex = dict(session.extracted or {})
    current = fd.FactoryDraft.model_validate(ex["draft"]) if ex.get("draft") else None
    draft, engine = extract(message, current, industry)
    comp = fd.completeness(draft, industry)
    reply = fd.summary_text(draft, comp, draft.language or "en") + _first_question(comp, draft.language or "en")
    ex.update({"kind": "setup", "draft": draft.model_dump(), "engine": engine, "reply": reply,
               "messages": ex.get("messages", []) + [{"role": "manager", "text": message}, {"role": "assistant", "text": reply}]})
    session.extracted = ex


NO_WORDS = ("no", "none", "no limits", "skip", "لا", "مفيش", "مفيش حدود", "لا يوجد")


def step_answers(session, answers: dict, industry: dict | None = None) -> None:
    """answers: {path: value} with paths from completeness() — e.g. {"machines.MIX.capacity_hours": 40, "budget": 150000}.
    Free-text answers (paths 'resources', 'routes.X', 'bom.X', 'demand.X', 'products', 'machines', 'resource_usage.X') go through the extractor."""
    ex = dict(session.extracted or {})
    draft = fd.FactoryDraft.model_validate(ex.get("draft") or {})
    for path, value in (answers or {}).items():
        parts = path.split(".")
        free_text = parts[0] in ("products", "machines") or (parts[0] in ("resources", "routes", "bom", "demand", "resource_usage") and len(parts) <= 2)
        if free_text and isinstance(value, str) and str(value).strip().lower() not in NO_WORDS:
            draft, _ = extract(value, draft, industry)
        else:
            fd.set_path(draft, path, value)
    comp = fd.completeness(draft, industry)
    reply = fd.summary_text(draft, comp, draft.language or "en") + _first_question(comp, draft.language or "en")
    ex.update({"draft": draft.model_dump(), "reply": reply,
               "messages": ex.get("messages", []) + [{"role": "manager", "text": ", ".join(f"{k} = {v}" for k, v in answers.items())}, {"role": "assistant", "text": reply}]})
    session.extracted = ex


def replace_draft(session, draft_dict: dict, industry: dict | None = None) -> None:
    """The owner edited the tables directly in the UI."""
    ex = dict(session.extracted or {})
    draft = fd.FactoryDraft.model_validate(draft_dict)
    ex.update({"draft": draft.model_dump(), "reply": fd.summary_text(draft, fd.completeness(draft, industry), draft.language or "en")})
    session.extracted = ex


def commit(db, session, factory, replace: bool = True, industry: dict | None = None) -> dict:
    """Write the draft into the factory tables (parents first). All-or-nothing: validated before any write."""
    from app.services import data_service
    ex = dict(session.extracted or {})
    draft = fd.FactoryDraft.model_validate(ex.get("draft") or {})
    comp = fd.completeness(draft, industry)
    if not comp["complete"]:
        return {"ok": False, "errors": [{"entity": q["field"], "row": 0, "field": q["path"], "issue": q["question_en"]} for q in comp["questions"] if not q.get("optional")]}
    rows = fd.to_rows(draft)
    errors = fd.validate_rows(rows)
    if errors:
        return {"ok": False, "errors": errors}
    if replace:
        for entity in reversed(ENTITY_ORDER):
            data_service.clear_rows(db, factory.id, entity)
    inserted = {}
    for entity in ENTITY_ORDER:
        if not rows.get(entity):
            inserted[entity] = 0; continue
        out = data_service.save_rows(db, factory.id, entity, rows[entity])
        if out["errors"]:
            db.rollback()
            return {"ok": False, "errors": [{"entity": entity, **e} for e in out["errors"]]}
        inserted[entity] = out["inserted"]
    if draft.currency:
        factory.currency = draft.currency
    if draft.business_name and factory.name.startswith("Factory"):
        factory.name = draft.business_name
    ex["committed"] = True
    session.extracted = ex
    db.commit()
    return {"ok": True, "inserted": inserted, "template": draft.template or "maximize_profit_v1",
            "demand_policy": draft.demand_policy or ("must_fulfil" if draft.template in ("minimize_cost_v1", "meet_demand_v1") else "shortage_allowed")}
