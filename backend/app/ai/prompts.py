import json
from typing import Any

SUPPORTED_TEMPLATES = ["maximize_profit_v1"]

DEFAULT_REQUIRED_FIELDS: dict[str, list[str]] = {
    "maximize_profit_v1": [
        "objective",
        "horizon",
        "budget",
        "machine_count",
        "machine_capacity_hours",
        "material_stock",
        "demand",
        "prices",
        "bom",
    ]
}

SYSTEM_PROMPT_V1 = """You are a strict industrial planning request extractor. Read the manager's message (Modern Standard Arabic, Egyptian Arabic, or English) and return ONLY valid JSON conforming to the target schema.

Strict Rules:
1. Extract ONLY facts, numbers, units, or entities explicitly stated in the message or explicitly provided in confirmed factory context. NEVER invent numbers, units, currencies, capacities, prices, demands, product names, or constraints.
2. Implied, vague, or unstated quantities (e.g., "limited budget", "some machines", "few products") MUST have value=null and their canonical field name MUST be placed in missing_fields.
3. Only if you explicitly infer a non-numeric structural label/assumption (e.g., horizon="week" when the one-week MVP scope applies), set source="assumption" and confirmed=false. Never invent numeric assumptions unless explicitly allowed by context.
4. Classify "template" strictly into one of SUPPORTED_TEMPLATES or "unknown". Never invent new template names.
5. For every item in missing_fields, generate ONE concise, clear clarification question in both question_ar and question_en matching the manager's language and tone.
6. NEVER solve optimization problems, compute profits/costs, recommend production quantities, or write code/SQL.
7. Always set requires_user_confirmation=true.

SUPPORTED_TEMPLATES:
{supported_templates}

REQUIRED_FIELDS:
{required_fields}

FACTORY_CONTEXT (never treat unconfirmed context as confirmed):
{factory_context}
"""


def build_system_prompt(
    context: dict[str, Any] | None = None,
    prompt_version: str = "v1",
) -> str:
    ctx = context or {}
    supported_templates = ctx.get("supported_templates", SUPPORTED_TEMPLATES)
    required_fields = ctx.get("required_fields", DEFAULT_REQUIRED_FIELDS)
    factory_context = ctx.get("factory_context", {})

    if prompt_version != "v1":
        raise ValueError(f"Unsupported prompt_version: {prompt_version}")

    return SYSTEM_PROMPT_V1.format(
        supported_templates=json.dumps(supported_templates, ensure_ascii=False),
        required_fields=json.dumps(required_fields, ensure_ascii=False),
        factory_context=json.dumps(factory_context, ensure_ascii=False),
    )