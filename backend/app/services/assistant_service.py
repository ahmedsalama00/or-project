"""AI assistant orchestration: choose engine (Gemini / offline), attach factory facts, keep a session, confirm.

Engine selection (settings.AI_MODE):
    auto    -> Gemini if GEMINI_API_KEY is set, otherwise offline rule-based extractor
    gemini  -> Gemini only (raises AIUnavailableError when not configured / failing)
    offline -> rule-based extractor only
The AI never solves. After extraction the backend marks fields that exist in the factory tables as
`source="uploaded_file"` (payload_builder.fill_from_factory_data) and computes the questions still open.
"""
from __future__ import annotations
import os
from app.ai.errors import AIUnavailableError
from app.ai.extraction import extract_business_request
from app.ai.offline_extractor import extract_offline
from app.services import payload_builder as pb


def _mode() -> str:
    try:
        from app.core.config import settings
        mode = getattr(settings, "AI_MODE", "auto"); key = getattr(settings, "GEMINI_API_KEY", "")
    except Exception:
        mode, key = os.getenv("AI_MODE", "auto"), os.getenv("GEMINI_API_KEY", "")
    if key and "GEMINI_API_KEY" not in os.environ:
        os.environ["GEMINI_API_KEY"] = key               # the AI module reads the key from the environment
    if mode == "auto":
        return "gemini" if key else "offline"
    return mode


def run_extraction(message: str, rows_by_entity: dict, currency: str) -> dict:
    """Returns a plain dict: ExtractionResult fields + engine + can_confirm + reply text."""
    ctx = pb.factory_context(rows_by_entity, currency)
    mode = _mode()
    if mode == "gemini":
        try:
            result = extract_business_request(message, context=ctx)
            engine = "gemini"
        except AIUnavailableError:
            raise
    else:
        result = extract_offline(message, context=ctx); engine = "offline"
    ex = result.model_dump()
    ex = pb.fill_from_factory_data(ex, rows_by_entity)
    ex["engine"] = engine
    ex["extracted_parameters"] = {k: v.get("value") for k, v in ex.get("fields", {}).items() if v.get("value") not in (None, "")}
    ex["is_mock"] = False
    ex["reply"] = reply_text(ex)
    return ex


def reply_text(ex: dict) -> str:
    ar = ex.get("language") == "ar"
    if ex.get("template") == "unknown":
        return ("لم أتعرف على نوع القرار. هل الهدف تعظيم الربح؟ (القالب الوحيد المدعوم حالياً)" if ar
                else "I could not classify the decision. Is the goal to maximize profit? (only template supported in this MVP)")
    if ex.get("missing_entities"):
        return (("بيانات المصنع ناقصة: " if ar else "Factory data is incomplete: ") + ", ".join(ex["missing_entities"])
                + (" — أضفها من صفحة البيانات أو الاستيراد." if ar else " — add them in Factory Data or Import File."))
    if ex.get("missing_fields"):
        qs = "\n".join("• " + (q["question_ar"] if ar else q["question_en"]) for q in ex.get("clarification_questions", []))
        return ("فهمت الهدف. محتاج أكمل البيانات التالية قبل المراجعة:\n" if ar else "Understood. I need the following before you can review:\n") + qs
    return ("كل الحقول الإلزامية موجودة. راجع القيم (خصوصاً المعلَّمة assumption) ثم أكّد. أنا لا أحسب الحل — المحرك الرياضي يحله بعد تأكيدك." if ar
            else "All required fields are present. Review the values (especially those marked 'assumption') and confirm. I do not compute the solution — the deterministic engine solves after your confirmation.")
