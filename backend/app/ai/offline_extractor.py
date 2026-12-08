"""Rule-based fallback extractor (no network, no key). Produces the SAME ExtractionResult schema as the Gemini
extractor (app/ai/schemas.py) so the rest of the backend does not care which engine ran.

Used when GEMINI_API_KEY is empty or AI_MODE=offline. It is deliberately conservative: it only reads numbers that
are literally in the message and never fills anything else.
"""
from __future__ import annotations
import re
from app.ai.prompts import DEFAULT_REQUIRED_FIELDS
from app.ai.schemas import ClarificationQuestion, ExtractedField, ExtractionResult
from app.ai.extraction import FALLBACK_QUESTIONS, _detect_language

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
AR_WORDS = {"واحدة": 1, "واحد": 1, "اتنين": 2, "اثنين": 2, "تلات": 3, "ثلاث": 3, "ثلاثة": 3, "تلاتة": 3, "اربع": 4, "أربع": 4, "أربعة": 4, "خمس": 5, "خمسة": 5, "ست": 6, "ستة": 6}
EN_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
QUESTIONS_AR = {"budget": "ما هي ميزانية التشغيل لهذا الأسبوع، وبأي عملة؟", "machine_capacity_hours": "كل ماكينة متاحة كام ساعة في الأسبوع؟",
                "material_stock": "ما هو المخزون الحالي من كل خامة؟", "demand": "ما هو الطلب لكل منتج في كل منطقة؟",
                "prices": "ما هي أسعار البيع وتكاليف الإنتاج؟", "bom": "كل وحدة منتج محتاجة كام من كل خامة (BOM)؟",
                "machine_count": "عدد الماكينات المتاحة؟", "objective": "ما هو الهدف (مثلاً تعظيم الربح)؟", "horizon": "ما هي فترة التخطيط (أسبوع؟)"}


def _num(s: str):
    s = s.translate(AR_DIGITS).replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|K|ألف|الف|thousand|m|M|مليون|million)?", s)
    if not m: return None
    v = float(m.group(1)); suf = (m.group(2) or "").lower()
    if suf in ("k", "ألف", "الف", "thousand"): v *= 1000
    if suf in ("m", "مليون", "million"): v *= 1_000_000
    return v


def extract_offline(message: str, context: dict | None = None) -> ExtractionResult:
    ctx = context or {}; low = message.lower(); lang = _detect_language(message)
    fields: dict[str, ExtractedField] = {}
    template = "unknown"
    if re.search(r"ربح|أرباح|profit", low):
        fields["objective"] = ExtractedField(value="maximize_profit", source="user"); template = "maximize_profit_v1"
    if re.search(r"أسبوع|اسبوع|week", low):
        fields["horizon"] = ExtractedField(value="week", source="user")
    m = re.search(r"(ميزاني\S*|budget)\D{0,25}?([\d٠-٩][\d٠-٩,\.]*\s*(?:k|K|ألف|الف|thousand|مليون|million|m|M)?)", message, re.I)
    if m:
        cur = "EGP" if re.search(r"جنيه|egp|le\b", low) else ("USD" if re.search(r"\$|usd|دولار", low) else None)
        fields["budget"] = ExtractedField(value=_num(m.group(2)), unit=cur or ctx.get("factory_context", {}).get("currency"), source="user")
    words = "|".join(list(AR_WORDS) + list(EN_WORDS))
    m = re.search(r"([\d٠-٩]+|" + words + r")\s*(ماكين\S*|مكن|machines?)", message, re.I)
    if m:
        tok = m.group(1).translate(AR_DIGITS)
        n = int(tok) if tok.isdigit() else (AR_WORDS.get(tok) or EN_WORDS.get(tok.lower()))
        fields["machine_count"] = ExtractedField(value=n, unit="count", source="user")
    elif "ماكينتين" in message:
        fields["machine_count"] = ExtractedField(value=2, unit="count", source="user")
    m = re.search(r"([\d٠-٩][\d٠-٩,]*)\s*(وحدة|وحدات|units?)", message, re.I)
    if m: fields["target_output"] = ExtractedField(value=_num(m.group(1)), unit="units", source="user")
    if re.search(r"كل الطلب|تلبية|تلبي|all demand|fulfil|fulfill|meet (all )?demand", low):
        fields["demand_policy"] = ExtractedField(value="must_fulfil", source="user")
    elif re.search(r"عجز|shortage|نقص", low):
        fields["demand_policy"] = ExtractedField(value="shortage_allowed", source="user")
    required = ctx.get("required_fields", DEFAULT_REQUIRED_FIELDS).get("maximize_profit_v1", [])
    missing = [f for f in required if fields.get(f) is None or fields[f].value is None]
    questions = [ClarificationQuestion(field=f, question_ar=QUESTIONS_AR.get(f, FALLBACK_QUESTIONS.get(f, (f, f))[0]),
                                       question_en=FALLBACK_QUESTIONS.get(f, (f, f))[1]) for f in missing]
    return ExtractionResult(template=template, language=lang, fields=fields, missing_fields=missing,
                            clarification_questions=questions, requires_user_confirmation=True)
