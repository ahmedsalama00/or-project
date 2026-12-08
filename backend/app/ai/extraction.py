import json
import re
from typing import Any, Optional
from pydantic import ValidationError

from app.ai.errors import AIUnavailableError
from app.ai.gemini_client import GeminiClient
from app.ai.prompts import DEFAULT_REQUIRED_FIELDS, build_system_prompt
from app.ai.schemas import ClarificationQuestion, ExtractedField, ExtractionResult

FALLBACK_QUESTIONS: dict[str, tuple[str, str]] = {
    "objective": (
        "What is your primary objective (e.g., maximize profit for the week)?",
        "What is your primary objective (e.g., maximize profit for the week)?",
    ),
    "horizon": (
        "What is the planning horizon (e.g., one week)?",
        "What is the planning horizon (e.g., one week)?",
    ),
    "budget": (
        "What is the available budget and in which currency?",
        "What is the available budget and in which currency?",
    ),
    "machine_count": (
        "How many machines are available for production?",
        "How many machines are available for production?",
    ),
    "machine_capacity_hours": (
        "How many operating hours are available per machine per week?",
        "How many operating hours are available per machine per week?",
    ),
    "material_stock": (
        "What is the available stock and unit for each raw material?",
        "What is the available stock and unit for each raw material?",
    ),
    "demand": (
        "What is the expected demand for each product per region?",
        "What is the expected demand for each product per region?",
    ),
    "prices": (
        "What are the selling prices and production/material costs?",
        "What are the selling prices and production/material costs?",
    ),
    "bom": (
        "What is the bill of materials (BOM) and machine time per unit?",
        "What is the bill of materials (BOM) and machine time per unit?",
    ),
}


def _detect_language(text: str) -> str:
    """Detect whether the message contains Arabic script."""
    return "ar" if re.search(r"[\u0600-\u06FF]", text) else "en"


def _build_unknown_fallback(message: str) -> ExtractionResult:
    """Build a safe fallback result when input is empty or model output is invalid."""
    lang = _detect_language(message)
    return ExtractionResult(
        template="unknown",
        language=lang,
        fields={},
        missing_fields=[
            "objective",
            "budget",
            "machine_count",
            "machine_capacity_hours",
            "material_stock",
            "demand",
            "prices",
            "bom",
        ],
        clarification_questions=[
            ClarificationQuestion(
                field="objective",
                question_ar="Could you clarify your weekly planning objective (e.g., maximize profit), budget, and available machines?",
                question_en="Could you clarify your weekly planning objective (e.g., maximize profit), budget, and available machines?",
            )
        ],
        requires_user_confirmation=True,
    )


def _reconcile_missing_fields(
    result: ExtractionResult,
    required_fields_map: dict[str, list[str]],
) -> ExtractionResult:
    """Reconcile missing required fields and ensure every missing field has a question."""
    if result.template == "unknown":
        return result

    required = required_fields_map.get(result.template, [])
    existing_questions = {q.field: q for q in result.clarification_questions}

    computed_missing: list[str] = list(result.missing_fields)
    for field_name in required:
        field_obj: Optional[ExtractedField] = result.fields.get(field_name)
        if field_obj is None or field_obj.value is None:
            if field_name not in computed_missing:
                computed_missing.append(field_name)

    reconciled_questions: list[ClarificationQuestion] = []
    for field_name in computed_missing:
        if field_name in existing_questions:
            reconciled_questions.append(existing_questions[field_name])
        else:
            q_ar, q_en = FALLBACK_QUESTIONS.get(
                field_name,
                (
                    f"Please provide the value for required field: {field_name}",
                    f"Please provide the value for required field: {field_name}",
                ),
            )
            reconciled_questions.append(
                ClarificationQuestion(field=field_name, question_ar=q_ar, question_en=q_en)
            )

    result.missing_fields = computed_missing
    result.clarification_questions = reconciled_questions
    result.requires_user_confirmation = True
    return result


def extract_business_request(
    message: str,
    context: Optional[dict[str, Any]] = None,
    prompt_version: str = "v1",
    client: Optional[GeminiClient] = None,
) -> ExtractionResult:
    """Extract structured business planning fields from a manager message."""
    if not message or not message.strip():
        return _build_unknown_fallback(message or "")

    ctx = context or {}
    required_fields_map = ctx.get("required_fields", DEFAULT_REQUIRED_FIELDS)
    system_prompt = build_system_prompt(context=ctx, prompt_version=prompt_version)
    gemini = client or GeminiClient()

    try:
        raw_text = gemini.generate_structured_extraction(
            system_prompt=system_prompt,
            user_message=message.strip(),
        )
    except AIUnavailableError:
        raise

    try:
        parsed_json = json.loads(raw_text)
        validated = ExtractionResult.model_validate(parsed_json)
        return _reconcile_missing_fields(validated, required_fields_map)
    except (json.JSONDecodeError, ValidationError, TypeError):
        return _build_unknown_fallback(message)