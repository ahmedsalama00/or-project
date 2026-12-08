"""Factory Setup from conversation — the AI builds the WHOLE factory model from what the owner says.

A perfume maker, a bakery, a furniture workshop: the owner describes products, machines, materials,
recipes, demand, prices and budget in Arabic or English. We turn that into a `FactoryDraft` — the exact
nine tables the optimizer needs — then:

    completeness(draft)   -> what is still missing + bilingual questions (never invented)
    merge(old, new)       -> conversation continuation (new facts overwrite, nothing is dropped)
    to_rows(draft)        -> rows for data_service.save_rows (products, machines, ... budget)
    validate_rows(draft)  -> the same row validation the import uses, without a database

Two extraction engines, identical output schema:
    extract_draft_gemini(message, current_draft)   -> Gemini with a strict JSON schema prompt
    extract_draft_offline(message, current_draft)  -> rule-based parser (no key / no internet)

Rule that never changes: the AI never invents a number. Unknown = null -> becomes a question.
"""
from __future__ import annotations
import json
import re
from typing import Optional

from pydantic import BaseModel, Field, ValidationError

from app.ai.errors import AIUnavailableError
from app.ai.gemini_client import GeminiClient

TEMPLATES = ["maximize_profit_v1", "minimize_cost_v1", "maximize_output_v1", "meet_demand_v1"]


# ------------------------------------------------------------------------------------- schema
class DProduct(BaseModel):
    code: str
    name: str = ""
    unit: str = "unit"


class DMachine(BaseModel):
    code: str
    name: str = ""
    capacity_hours: Optional[float] = None          # per planning period


class DMaterial(BaseModel):
    code: str
    name: str = ""
    unit: str = "unit"
    purchase_cost: Optional[float] = None
    purchase_limit: Optional[float] = None          # None = unknown -> question; 0 = cannot buy
    stock: Optional[float] = None                   # None -> assumed 0 (flagged as assumption)


class DRegion(BaseModel):
    code: str
    name: str = ""
    transport_capacity: Optional[float] = None


class DRoute(BaseModel):
    product_code: str
    machine_code: str
    time_per_unit: Optional[float] = None           # hours per unit
    cost_per_unit: Optional[float] = None           # conversion cost per unit (materials excluded)


class DBom(BaseModel):
    product_code: str
    material_code: str
    qty_per_unit: Optional[float] = None


class DResource(BaseModel):
    code: str
    name: str = ""
    unit: str = "h"
    capacity: Optional[float] = None               # per planning period
    cost_per_unit: Optional[float] = None          # None -> assumed 0


class DResourceUsage(BaseModel):
    product_code: str
    resource_code: str
    qty_per_unit: Optional[float] = None


class DDemand(BaseModel):
    product_code: str
    region_code: str
    quantity: Optional[float] = None
    price: Optional[float] = None
    ship_cost: Optional[float] = None


class FactoryDraft(BaseModel):
    business_name: str = ""
    business_type: str = ""
    language: str = "en"
    currency: str = ""
    horizon: str = "week"
    template: Optional[str] = None                   # which decision the owner wants
    demand_policy: Optional[str] = None              # must_fulfil | shortage_allowed
    budget: Optional[float] = None
    products: list[DProduct] = []
    machines: list[DMachine] = []
    materials: list[DMaterial] = []
    regions: list[DRegion] = []
    routes: list[DRoute] = []
    bom: list[DBom] = []
    demand: list[DDemand] = []
    resources: list[DResource] = []                  # labour hours, MWh, tank litres, furnace tons ...
    resource_usage: list[DResourceUsage] = []
    resources_declined: bool = False                 # owner said there are no such limits
    assumptions: list[str] = []                      # what we assumed (shown to the owner)
    notes: list[str] = []                            # anything said that does not fit the model


JSON_SCHEMA_DOC = """{
  "business_name": "string", "business_type": "string (e.g. perfume factory, bakery)", "language": "ar|en",
  "currency": "string or ''", "horizon": "week|month|day|...", "template": "maximize_profit_v1|minimize_cost_v1|maximize_output_v1|meet_demand_v1|null",
  "demand_policy": "must_fulfil|shortage_allowed|null", "budget": "number|null",
  "products":  [{"code": "short id", "name": "string", "unit": "bottle|kg|piece|..."}],
  "machines":  [{"code": "short id", "name": "string", "capacity_hours": "number|null  (hours available per horizon)"}],
  "materials": [{"code": "short id", "name": "string", "unit": "kg|litre|piece|...", "purchase_cost": "number|null per unit", "purchase_limit": "number|null max purchasable per horizon", "stock": "number|null on hand"}],
  "regions":   [{"code": "short id", "name": "string", "transport_capacity": "number|null units per horizon"}],
  "routes":    [{"product_code": "", "machine_code": "", "time_per_unit": "number|null hours per unit", "cost_per_unit": "number|null conversion cost per unit, materials excluded"}],
  "bom":       [{"product_code": "", "material_code": "", "qty_per_unit": "number|null material units per product unit"}],
  "demand":    [{"product_code": "", "region_code": "", "quantity": "number|null", "price": "number|null selling price per unit", "ship_cost": "number|null per unit"}],
  "resources": [{"code": "short id", "name": "string", "unit": "h|MWh|litre|ton|...", "capacity": "number|null available per horizon", "cost_per_unit": "number|null"}],
  "resource_usage": [{"product_code": "", "resource_code": "", "qty_per_unit": "number|null resource units per product unit"}],
  "resources_declined": "true only if the owner explicitly says there are no labour/energy/tank/furnace limits",
  "assumptions": ["strings"], "notes": ["strings"]
}"""

SYSTEM_PROMPT = f"""You are the data-intake assistant of an industrial planning system. The owner of ANY kind of production
business (perfumes, food, furniture, textiles, chemicals...) describes their operation in Arabic or English.
Your ONLY job: convert what they said into the JSON below. You do not plan, do not optimize, do not advise.

Return ONLY valid JSON with exactly this shape:
{JSON_SCHEMA_DOC}

Rules (strict):
1. NEVER invent a number. If a value was not stated, use null. Do not guess capacities, prices, costs or demand.
2. Create short stable codes from names (e.g. "Oud perfume" -> "OUD", "Mixing machine" -> "MIX"). Reuse codes already present in CURRENT_DRAFT.
3. A product that is made on a machine => one route per (product, machine) the owner mentioned. Time per unit and cost per unit null if not stated.
4. Recipes/ingredients => bom lines. Quantities per ONE unit of product; if the owner gave a batch recipe, convert only if the batch size was stated, otherwise keep null and add a note.
5. If no region/customer area is mentioned, create one region {{"code":"MAIN","name":"Main market","transport_capacity":null}} and put all demand there.
6. Selling prices belong to demand lines. Purchase prices belong to materials.
7. "I must deliver everything" => demand_policy must_fulfil; "sell what is profitable" => shortage_allowed; else null.
8. Goal words: profit => maximize_profit_v1; lowest cost => minimize_cost_v1; as many units as possible => maximize_output_v1; "can I meet all orders within budget" => meet_demand_v1; else null.
9. You receive CURRENT_DRAFT (may be empty). Return the FULL updated draft: keep everything already known, update what the owner changed, add new items. Never delete unless the owner says so.
10. Put everything that does not fit the model into notes. Put every assumption you made (e.g. unit conversion) into assumptions.
11. Units: keep the owner's units (bottles, litres, kg). Hours must be hours (convert minutes, say so in assumptions).
12. Shared limits that are not a machine — labour hours, electricity MWh, gas, furnace/melt-shop tons, tank litres, QC hours — are `resources`
    (capacity per horizon, cost per unit). How much of each one unit of a product consumes is a `resource_usage` line. Machines = the lines/mills that
    have hours per unit per product. Never turn a resource into a machine or a material.
"""


# ------------------------------------------------------------------------------------- helpers
def _lang(text: str) -> str:
    return "ar" if re.search(r"[\u0600-\u06FF]", text) else "en"


def _code(name: str, existing: set[str], prefix: str = "X") -> str:
    base = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]+", "", name).upper()[:8] or "ITEM"
    if re.search(r"[\u0600-\u06FF]", base):           # Arabic name -> readable sequential code (P1, M1, K1)
        n = 1
        while f"{prefix}{n}" in existing:
            n += 1
        existing.add(f"{prefix}{n}")
        return f"{prefix}{n}"
    code, i = base, 2
    while code in existing:
        code = f"{base}{i}"; i += 1
    existing.add(code)
    return code


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if not m:
            raise
        return json.loads(m.group(0))


# ------------------------------------------------------------------------------------- Gemini
def extract_draft_gemini(message: str, current: FactoryDraft | None = None, client: GeminiClient | None = None, industry_context: str = "") -> FactoryDraft:
    client = client or GeminiClient()
    user = f"CURRENT_DRAFT:\n{(current or FactoryDraft()).model_dump_json()}\n\nOWNER_MESSAGE:\n{message}"
    system = SYSTEM_PROMPT + ("\n" + industry_context if industry_context else "")
    raw = client.generate_structured_extraction(system, user)
    try:
        data = _parse_json(raw)
        draft = FactoryDraft.model_validate(data)
    except (ValueError, ValidationError) as exc:
        raise AIUnavailableError(f"Gemini returned an unusable draft: {exc}") from exc
    if not draft.language:
        draft.language = _lang(message)
    return merge(current, draft) if current else draft


# ------------------------------------------------------------------------------------- offline parser
_NUM = r"(\d+(?:[.,]\d+)?)"
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_KW = {
    "machine": r"(?:machines?|ماكين(?:ة|ات)|مكن(?:ة|ات)|آلة|آلات|خط|line)",
    "hours": r"(?:h|hrs?|hours?|ساع(?:ة|ات))",
    "material": r"(?:materials?|raw|ingredients?|خام(?:ة|ات)|مواد|مادة|مكون(?:ات)?)",
    "product": r"(?:products?|منتج(?:ات)?|أصناف|صنف)",
    "price": r"(?:price|sell(?:s|ing)?(?: at| for)?|@|at|for|each at|بسعر|سعر(?:ه|ها)?|يتباع ب|بـ?)",
    "demand": r"(?:demand|orders?|units?|pcs|pieces|bottles?|طلب|طلبية|وحدة|وحدات|زجاجة|زجاجات|قطعة|قطع|عبوة|عبوات)",
    "budget": r"(?:budget|cash|ميزاني(?:ة|تي)|فلوس|رأس ?مال|معايا)",
    "cost": r"(?:costs?|price|بـ?سعر|تكلف(?:ة|ته|تها)?|يكلف|بـ)",
    "limit": r"(?:max(?:imum)?|limit|up to|at most|حد أقصى|أقصى|لحد)",
    "stock": r"(?:stock|in store|on hand|مخزون|عندي منه|متوفر)",
    "resource": r"(?:resources?|electricity|power|energy|labou?r|workers?|manpower|gas|steam|water supply|qc|lab hours|packaging hours|موارد|مورد|كهرباء|طاقة|عمال(?:ة)?|غاز|بخار|جودة|تغليف)",
    "runit": r"(?:mwh|kwh|h|hrs?|hours?|ساع(?:ة|ات)|ميجاوات(?: ساعة)?|ميجا|كيلووات|litres?|liters?|l|لتر|tons?|tonnes?|t|طن|mmbtu|m3|م3|units?|وحدة)",
}


def _kw(industry: dict | None) -> dict:
    """Keyword regexes, extended with the industry glossary (e.g. steel adds mill/درفلة to machines, ton/طن to demand units)."""
    out = dict(_KW)
    for key, extra in ((industry or {}).get("glossary_regex") or {}).items():
        if key in out:
            out[key] = out[key][:-1] + extra + ")"
    return out
_ALCH = r"[A-Za-z\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF \-']{0,30}?"


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def _spans(low: str, name: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"(?<![\w\u0600-\u06FF])" + re.escape(name) + r"(?![\w\u0600-\u06FF])", low)]


def _find_names(seg: str, names: dict[str, str], exclude: list[dict[str, str]] | None = None) -> dict[str, str]:
    """{name: code} for every known name occurring in `seg` as a whole word. Longer names win, and an
    occurrence inside a longer name of another entity type is ignored (e.g. product 'oud' inside material 'oud oil')."""
    low = seg.lower()
    taken: list[tuple[int, int]] = []
    for other in exclude or []:
        for n in other:
            if len(n) > 0:
                taken += [sp for sp in _spans(low, n) if any(sp[0] <= s < sp[1] for s in range(sp[0], sp[1]))]
    out: dict[str, str] = {}
    for name in sorted(names, key=len, reverse=True):
        for a, b in _spans(low, name):
            if any(x <= a < y for x, y in taken):
                continue
            taken.append((a, b)); out[name] = names[name]; break
    return out


def _k_scale(text_after: str) -> float:
    return 1000.0 if re.match(r"\s*(?:k|ألف|الف|thousand)", text_after, flags=re.I) else (1_000_000.0 if re.match(r"\s*(?:m|مليون|million)", text_after, flags=re.I) else 1.0)


def extract_draft_offline(message: str, current: FactoryDraft | None = None, industry: dict | None = None) -> FactoryDraft:
    """Pattern-based intake for structured sentences such as
       'Machines: mixing 40 hours, bottling 30 hours. Products: Oud 500 bottles at 300, Rose 300 at 200.
        Materials: alcohol 50 per litre max 1000 stock 200. Oud needs 0.5 litre alcohol. Oud on mixing 0.1 h cost 5. Budget 200k.'
       Arabic equivalents are handled for the common phrasings. Anything it cannot parse goes to notes."""
    KW = _kw(industry)
    text = message.translate(_AR_DIGITS)
    text = re.sub(r"لل(?:تر|يتر)\b", "لكل لتر", text)                      # "95 للتر" -> "95 لكل لتر" so the unit is recognised
    text = re.sub(r"لل(كيلو|قطعة|طن|زجاجة)\b", r"لكل \1", text)
    d = FactoryDraft(language=_lang(message))
    codes = {x.code for x in (current.products + current.machines + current.materials + current.regions + current.resources)} if current else set()
    if industry and not (current and current.business_type):
        d.business_type = industry["name"]["en"]
    lower = text.lower()
    # currency / budget
    cur = re.search(r"\b(EGP|USD|EUR|SAR|AED|جنيه|دولار|ريال|درهم)\b", text, flags=re.I)
    if cur:
        d.currency = {"جنيه": "EGP", "دولار": "USD", "ريال": "SAR", "درهم": "AED"}.get(cur.group(1), cur.group(1).upper())
    m = re.search(KW["budget"] + r"[^\d]{0,25}" + _NUM + r"(\s*(?:k|m|ألف|الف|مليون|thousand|million))?", text, flags=re.I)
    if m:
        d.budget = _f(m.group(1)) * _k_scale(m.group(2) or "")
    # horizon / policy / template
    if re.search(r"\b(month|شهر)", lower): d.horizon = "month"
    elif re.search(r"\b(day|يوم)", lower): d.horizon = "day"
    if re.search(r"must (?:deliver|fulfil|meet)|all orders|كل الطلب|لازم أسلم|لازم اسلم|كل الأوردرات", lower): d.demand_policy = "must_fulfil"
    elif re.search(r"profitable|what sells|اللي يكسب|اللي يربح", lower): d.demand_policy = "shortage_allowed"
    if re.search(r"profit|ربح|مكسب", lower): d.template = "maximize_profit_v1"
    elif re.search(r"(lowest|minimum|least|minimi[sz]e|أقل|اقل) (?:total )?(?:cost|تكلفة|تكاليف)", lower): d.template = "minimize_cost_v1"
    elif re.search(r"as many|maximum output|max(?:imi[sz]e)? (?:output|production|units)|أكبر (?:كمية|انتاج|إنتاج)|اكبر", lower): d.template = "maximize_output_v1"
    elif re.search(r"can i (?:meet|deliver|cover)|within (?:the |my )?budget|أقدر أغطي|اقدر اغطي|هل أقدر", lower): d.template = "meet_demand_v1"

    segs = [s.strip() for s in re.split(r"(?<!\d)\.|\.(?!\d)|[\n;؛]+", text) if s.strip()]
    # ---- machines: "<name> machine 40 hours" / "ماكينة <name> 40 ساعة" / "machines: mixing 40h, bottling 30h"
    res_cue = re.compile(KW["resource"], re.I)
    use_cue = re.compile(r"\b(?:needs?|requires?|uses?|takes|consumes?|contains?)\b|\bon\b|يحتاج|محتاج|بياخد|ياخد|يستهلك|على", re.I)
    header = lambda key, seg: re.search(KW[key] + r"\s*[:：]", seg, flags=re.I) is not None
    for seg in segs:
        if use_cue.search(seg) and not header("machine", seg):
            continue                                    # "<product> on <machine> 0.04 hours" is a route, not a machine
        if re.search(KW["machine"], seg, flags=re.I) and not (res_cue.search(seg) and not header("machine", seg)):
            body = re.sub(r"^.*?" + KW["machine"] + r"\s*[:：\-]?\s*", "", seg, count=1, flags=re.I) if re.match(r"^\s*(?:\d+\s*)?" + KW["machine"], seg, flags=re.I) else seg
            for mm in re.finditer(r"(" + _ALCH + r")\s*(?:" + _KW["machine"] + r")?\s*[:\-]?\s*(?:with |has |available |متاحة |بتشتغل |تشتغل )?" + _NUM + r"\s*" + KW["hours"], body, flags=re.I):
                name = re.sub(r"^\s*(?:and|و|,|،)\s+", "", mm.group(1).strip(), flags=re.I)
                name = re.sub(r"^" + _KW["machine"] + r"\s+|\s+" + _KW["machine"] + r"\s*$", "", name, flags=re.I).strip(" ,،")
                name = re.sub(r"\s+", " ", name)
                if not name or re.fullmatch(r"\d+", name): continue
                d.machines.append(DMachine(code=_code(name, codes, "M"), name=name, capacity_hours=_f(mm.group(2))))
    # ---- materials: "<name> 50 per litre, max 1000, stock 200" (segment mentions material keyword or per-unit price)
    for seg in segs:
        if res_cue.search(seg) and not re.search(KW["material"] + r"\s*[:：]", seg, flags=re.I):
            continue
        if re.search(KW["material"], seg, flags=re.I) or re.search(r"\bper (?:kg|litre|liter|l|kilo|piece|unit)|للكيلو|لليتر|للتر|للقطعة", seg, flags=re.I):
            body = re.sub(r"^.*?" + KW["material"] + r"\s*[:：\-]?\s*", "", seg, count=1, flags=re.I)
            for part in re.split(r",|،| and | و ", body):
                mm = re.search(r"(" + _ALCH + r")\s*(?:" + KW["cost"] + r")?\s*" + _NUM + r"\s*(?:per|/|لل|لكل)?\s*(kg|kilo|litre|liter|l|g|gram|piece|unit|tons?|tonnes?|كيلو|لتر|يتر|جرام|قطعة|وحدة|طن)?", part, flags=re.I)
                if not mm: continue
                name = mm.group(1).strip(" :-،,")
                if not name or re.search(_KW["machine"] + "|" + _KW["product"], name, flags=re.I): continue
                unit = (mm.group(3) or "unit").lower()
                unit = {"liter": "litre", "l": "litre", "kilo": "kg", "لتر": "litre", "يتر": "litre", "كيلو": "kg", "جرام": "g", "قطعة": "piece", "وحدة": "unit", "tons": "ton", "tonnes": "ton", "طن": "ton"}.get(unit, unit)
                mat = DMaterial(code=_code(name, codes, "K"), name=name, unit=unit, purchase_cost=_f(mm.group(2)))
                lim = re.search(KW["limit"] + r"\s*" + _NUM, part, flags=re.I); st = re.search(KW["stock"] + r"\s*" + _NUM, part, flags=re.I)
                if lim: mat.purchase_limit = _f(lim.group(1))
                if st: mat.stock = _f(st.group(1))
                d.materials.append(mat)
    # ---- resources: 'Resources: electricity 2200 MWh cost 2400, melt shop 3000 ton, labour 9000 hours cost 45' / 'موارد: كهرباء 2200 ميجاوات تكلفة 2400'
    if re.search(r"\b(?:no|without|مفيش|لا يوجد|بدون)\s+(?:other |extra |)?(?:limits?|resources?|حدود|موارد|قيود)", text, flags=re.I):
        d.resources_declined = True
    for seg in segs:
        if not res_cue.search(seg): continue
        if use_cue.search(seg) and not header("resource", seg):
            continue                                    # "<product> uses 0.6 MWh electricity" is a usage line, handled below
        is_header = header("resource", seg)
        body = re.sub(r"^.*?" + KW["resource"] + r"\s*[:：]\s*", "", seg, count=1, flags=re.I)
        for part in re.split(r",|،| and | و ", body):
            mm = re.search(r"(" + _ALCH + r")\s*[:\-]?\s*" + _NUM + r"\s*(" + KW["runit"] + r")?(?![\w\u0600-\u06FF])", part, flags=re.I)
            if not mm: continue
            name = mm.group(1).strip(" :-،,")
            if not name or re.fullmatch(r"\d+", name) or name.lower() in {p.name.lower() for p in d.products} or re.search(_KW["machine"] + "|" + _KW["material"] + "|" + _KW["budget"], name, flags=re.I): continue
            if not is_header and not res_cue.search(name): continue     # outside a "Resources:" list the name itself must be a resource word
            unit = (mm.group(3) or "unit").lower()
            unit = {"hours": "h", "hour": "h", "hrs": "h", "hr": "h", "ساعة": "h", "ساعات": "h", "ميجاوات": "MWh", "ميجاوات ساعة": "MWh", "ميجا": "MWh", "mwh": "MWh", "kwh": "kWh",
                    "liters": "litre", "litres": "litre", "liter": "litre", "l": "litre", "لتر": "litre", "tons": "ton", "tonnes": "ton", "t": "ton", "طن": "ton", "mmbtu": "MMBtu", "units": "unit", "وحدة": "unit"}.get(unit, unit)
            r = DResource(code=_code(name, codes, "G"), name=name, unit=unit, capacity=_f(mm.group(2)))
            c = re.search(r"(?:" + KW["cost"] + r")\s*" + _NUM, part[mm.end():], flags=re.I)
            if c: r.cost_per_unit = _f(c.group(1))
            d.resources.append(r)
    res_names = {x.name.lower(): x.code for x in d.resources + (current.resources if current else [])}
    mat_names = {x.name.lower(): x.code for x in d.materials + (current.materials if current else [])}
    mach_names = {x.name.lower(): x.code for x in d.machines + (current.machines if current else [])}
    prod_seen: set[str] = set()
    # ---- products with demand & price: "Oud 500 bottles at 300" / "500 bottles of Oud at 300" / "عود 500 زجاجة بسعر 300"
    for seg in segs:
        if (re.search(KW["machine"] + "|" + KW["material"] + "|" + KW["budget"], seg, flags=re.I) or res_cue.search(seg)) and not re.search(KW["product"], seg, flags=re.I):
            continue
        body = re.sub(r"^.*?" + KW["product"] + r"\s*[:：\-]?\s*", "", seg, count=1, flags=re.I)
        for part in re.split(r",|،| and | و ", body):
            mm = re.search(r"(" + _ALCH + r")\s*[:\-]?\s*" + _NUM + r"\s*(?:" + KW["demand"] + r")?\s*(?:" + KW["price"] + r")\s*" + _NUM, part, flags=re.I) \
                or re.search(_NUM + r"\s*(?:" + KW["demand"] + r")?\s*(?:of|من)\s*(" + _ALCH + r")\s*(?:" + KW["price"] + r")\s*" + _NUM, part, flags=re.I)
            if not mm: continue
            g = mm.groups()
            name, qty, price = (g[0], g[1], g[2]) if not re.fullmatch(r"\d+(?:[.,]\d+)?", g[0]) else (g[1], g[0], g[2])
            name = re.sub(r"^(?:and|و)\s+", "", name).strip(" :-،,")
            if not name or name.lower() in mat_names or name.lower() in mach_names or name.lower() in prod_seen: continue
            prod_seen.add(name.lower())
            unit_m = re.search(KW["demand"], part, flags=re.I)
            code = _code(name, codes, "P")
            d.products.append(DProduct(code=code, name=name, unit=(unit_m.group(0).lower() if unit_m and unit_m.group(0).lower() not in ("demand", "orders", "order", "طلب", "طلبية") else "unit")))
            d.demand.append(DDemand(product_code=code, region_code="MAIN", quantity=_f(qty), price=_f(price)))
    prod_names = {x.name.lower(): x.code for x in d.products + (current.products if current else [])}
    # ---- routes: "<product> on <machine> 0.1 h cost 5" / "<product> takes 0.1 hours on <machine>"
    seen_routes: set = set()
    for seg in segs:
        mach_hits = _find_names(seg, mach_names)
        for pc in _find_names(seg, prod_names, exclude=[mach_names, mat_names]).values():
            for mc in mach_hits.values():
                if (pc, mc) in seen_routes: continue
                pn = next(n for n, c in prod_names.items() if c == pc); mn = next(n for n, c in mach_names.items() if c == mc)
                t = re.search(_NUM + r"\s*" + KW["hours"], seg, flags=re.I) or re.search(_NUM + r"\s*(?:min(?:ute)?s?|دقيقة|دقائق)", seg, flags=re.I)
                c = re.search(KW["cost"] + r"\s*" + _NUM, seg, flags=re.I)
                tpu = None
                if t:
                    tpu = _f(t.group(1)) / (60.0 if re.search(r"min|دقيق", t.group(0), flags=re.I) else 1.0)
                    if re.search(r"min|دقيق", t.group(0), flags=re.I): d.assumptions.append(f"{pn} on {mn}: minutes converted to hours")
                d.routes.append(DRoute(product_code=pc, machine_code=mc, time_per_unit=tpu, cost_per_unit=_f(c.group(1)) if c else None))
                seen_routes.add((pc, mc))
    # ---- bom: "<product> needs 0.5 litre <material>" / "<product> يحتاج 0.5 لتر <material>"
    seen_bom: set = set()
    bom_cue = re.compile(r"\b(?:needs?|requires?|uses?|takes|consumes?|contains?|made (?:of|from|with)|recipe|per unit|each unit)\b|يحتاج|محتاج|بياخد|ياخد|يستهلك|مكون(?:ات)?ه?|وصف(?:ة|ته)|يتعمل من|بيتعمل من", re.I)
    for seg in segs:
        if not bom_cue.search(seg): continue
        mat_hits = _find_names(seg, mat_names, exclude=[res_names] if res_names else None)
        res_hits = _find_names(seg, res_names, exclude=[mat_names]) if res_names else {}
        for pc in _find_names(seg, prod_names, exclude=[mat_names, mach_names, res_names]).values():
            for gc in res_hits.values():
                if any(u.product_code == pc and u.resource_code == gc for u in d.resource_usage): continue
                gn = next(n for n, c in res_names.items() if c == gc)
                q = re.search(_NUM + r"\s*(?:" + KW["runit"] + r")?\s*(?:of\s+|من\s+)?" + re.escape(gn), seg, flags=re.I)
                if q: d.resource_usage.append(DResourceUsage(product_code=pc, resource_code=gc, qty_per_unit=_f(q.group(1))))
            for mc in mat_hits.values():
                if (pc, mc) in seen_bom: continue
                pn = next(n for n, c in prod_names.items() if c == pc); mn = next(n for n, c in mat_names.items() if c == mc)
                q = re.search(_NUM + r"\s*(?:kg|g|gram|litre|liter|l|ml|piece|units?|tons?|tonnes?|كيلو|جرام|لتر|مل|قطعة|وحدة|طن)?\s*(?:of\s+|من\s+)?" + re.escape(mn), seg, flags=re.I)
                if q:
                    val = _f(q.group(1))
                    if re.search(r"\bml\b|مل\b", q.group(0), flags=re.I): val /= 1000.0; d.assumptions.append(f"{pn}: ml converted to litre for {mn}")
                    if re.search(r"\bg\b|gram|جرام", q.group(0), flags=re.I): val /= 1000.0; d.assumptions.append(f"{pn}: grams converted to kg for {mn}")
                    d.bom.append(DBom(product_code=pc, material_code=mc, qty_per_unit=val))
                    seen_bom.add((pc, mc))
    if d.demand and not any(r.code == "MAIN" for r in (current.regions if current else [])):
        d.regions.append(DRegion(code="MAIN", name="Main market", transport_capacity=None))
        d.assumptions.append("No sales region mentioned — one region 'MAIN' created; its transport capacity is still a question.")
    if not (d.products or d.machines or d.materials or d.budget or d.routes or d.bom or d.template or d.resources or d.resource_usage or d.resources_declined):
        d.notes.append(message)
    return merge(current, d) if current else d


# ------------------------------------------------------------------------------------- merge / completeness
def _merge_list(old: list, new: list, key) -> list:
    out = {key(x): x for x in old}
    for n in new:
        k = key(n)
        if k in out:
            o = out[k]
            data = o.model_dump()
            for f, v in n.model_dump().items():
                if v not in (None, "", "unit", []) or f not in data:
                    data[f] = v
            out[k] = type(o).model_validate(data)
        else:
            out[k] = n
    return list(out.values())


def merge(old: FactoryDraft | None, new: FactoryDraft) -> FactoryDraft:
    if old is None:
        return new
    d = old.model_copy(deep=True)
    for f in ("business_name", "business_type", "currency", "template", "demand_policy"):
        if getattr(new, f): setattr(d, f, getattr(new, f))
    if new.horizon and new.horizon != "week": d.horizon = new.horizon
    if new.budget is not None: d.budget = new.budget
    d.language = new.language or d.language
    d.products = _merge_list(d.products, new.products, lambda x: x.code)
    d.machines = _merge_list(d.machines, new.machines, lambda x: x.code)
    d.materials = _merge_list(d.materials, new.materials, lambda x: x.code)
    d.regions = _merge_list(d.regions, new.regions, lambda x: x.code)
    d.routes = _merge_list(d.routes, new.routes, lambda x: (x.product_code, x.machine_code))
    d.bom = _merge_list(d.bom, new.bom, lambda x: (x.product_code, x.material_code))
    d.demand = _merge_list(d.demand, new.demand, lambda x: (x.product_code, x.region_code))
    d.resources = _merge_list(d.resources, new.resources, lambda x: x.code)
    d.resource_usage = _merge_list(d.resource_usage, new.resource_usage, lambda x: (x.product_code, x.resource_code))
    d.resources_declined = d.resources_declined or new.resources_declined
    d.assumptions = list(dict.fromkeys(d.assumptions + new.assumptions))
    d.notes = list(dict.fromkeys(d.notes + new.notes))
    return d


def _q(field: str, ar: str, en: str, path: str, optional: bool = False) -> dict:
    return {"field": field, "path": path, "question_ar": ar, "question_en": en, "optional": optional}


def completeness(d: FactoryDraft, industry: dict | None = None) -> dict:
    """Everything the optimizer still needs, as precise bilingual questions. Nothing is guessed.
    With an industry profile every question carries a small hint/example (hint_en / hint_ar) — a suggestion, never a default."""
    qs: list[dict] = []
    name = lambda lst, code: next((x.name or x.code for x in lst if x.code == code), code)
    if not d.products:
        qs.append(_q("products", "إيه المنتجات اللي بتعملها؟ (الاسم والوحدة: زجاجة/كيلو/قطعة)", "What products do you make? (name and unit: bottle / kg / piece)", "products"))
    if not d.machines:
        qs.append(_q("machines", "إيه الماكينات أو خطوط الإنتاج عندك، وكل واحدة متاحة كام ساعة في " + ("الأسبوع" if d.horizon == "week" else d.horizon) + "؟", f"Which machines / production lines do you have, and how many hours is each available per {d.horizon}?", "machines"))
    for m in d.machines:
        if m.capacity_hours is None:
            qs.append(_q("machine_capacity", f"ماكينة {m.name or m.code}: متاحة كام ساعة في الفترة؟", f"Machine {m.name or m.code}: how many hours is it available per {d.horizon}?", f"machines.{m.code}.capacity_hours"))
    for p in d.products:
        if not any(r.product_code == p.code for r in d.routes):
            qs.append(_q("route", f"{p.name or p.code}: بيتصنع على أنهي ماكينة، وبياخد كام ساعة (أو دقيقة) للوحدة، وتكلفة التشغيل للوحدة كام (من غير الخامات)؟",
                         f"{p.name or p.code}: which machine makes it, how many hours (or minutes) per unit, and what is the processing cost per unit (excluding materials)?", f"routes.{p.code}"))
    for r in d.routes:
        if r.time_per_unit is None:
            qs.append(_q("route_time", f"{name(d.products, r.product_code)} على {name(d.machines, r.machine_code)}: كام ساعة للوحدة؟", f"{name(d.products, r.product_code)} on {name(d.machines, r.machine_code)}: how many hours per unit?", f"routes.{r.product_code}.{r.machine_code}.time_per_unit"))
        if r.cost_per_unit is None:
            qs.append(_q("route_cost", f"{name(d.products, r.product_code)} على {name(d.machines, r.machine_code)}: تكلفة التشغيل للوحدة كام (عمالة/كهرباء، من غير الخامات)؟ لو مفيش قول صفر.", f"{name(d.products, r.product_code)} on {name(d.machines, r.machine_code)}: processing cost per unit (labour/energy, excluding materials)? Say 0 if none.", f"routes.{r.product_code}.{r.machine_code}.cost_per_unit"))
    for p in d.products:
        if not any(b.product_code == p.code for b in d.bom):
            qs.append(_q("bom", f"{p.name or p.code}: الوحدة الواحدة محتاجة إيه من الخامات وبكام كمية؟", f"{p.name or p.code}: which materials does one unit need, and how much of each?", f"bom.{p.code}"))
    for b in d.bom:
        if b.qty_per_unit is None:
            qs.append(_q("bom_qty", f"{name(d.products, b.product_code)}: محتاج كام {name(d.materials, b.material_code)} للوحدة؟", f"{name(d.products, b.product_code)}: how much {name(d.materials, b.material_code)} per unit?", f"bom.{b.product_code}.{b.material_code}.qty_per_unit"))
    for k in d.materials:
        if k.purchase_cost is None:
            qs.append(_q("material_cost", f"{k.name or k.code}: سعر الشراء للـ{k.unit} كام؟", f"{k.name or k.code}: purchase price per {k.unit}?", f"materials.{k.code}.purchase_cost"))
        if k.purchase_limit is None:
            qs.append(_q("material_limit", f"{k.name or k.code}: أقصى كمية تقدر تشتريها في الفترة؟ (لو مفيش حد قول رقم كبير)", f"{k.name or k.code}: maximum you can buy per {d.horizon}? (say a large number if unlimited)", f"materials.{k.code}.purchase_limit"))
    for p in d.products:
        if not any(x.product_code == p.code for x in d.demand):
            qs.append(_q("demand", f"{p.name or p.code}: الطلب المتوقع كام وحدة في الفترة، وسعر البيع للوحدة؟", f"{p.name or p.code}: expected demand (units per {d.horizon}) and selling price per unit?", f"demand.{p.code}"))
    for x in d.demand:
        if x.quantity is None:
            qs.append(_q("demand_qty", f"{name(d.products, x.product_code)}: الطلب كام وحدة؟", f"{name(d.products, x.product_code)}: how many units are demanded?", f"demand.{x.product_code}.{x.region_code}.quantity"))
        if x.price is None:
            qs.append(_q("price", f"{name(d.products, x.product_code)}: سعر البيع للوحدة؟", f"{name(d.products, x.product_code)}: selling price per unit?", f"demand.{x.product_code}.{x.region_code}.price"))
    for g in d.resources:
        if g.capacity is None:
            qs.append(_q("resource_capacity", f"{g.name or g.code}: الحد المتاح في الفترة كام ({g.unit})؟", f"{g.name or g.code}: how much is available per {d.horizon} ({g.unit})?", f"resources.{g.code}.capacity"))
    for u in d.resource_usage:
        if u.qty_per_unit is None:
            qs.append(_q("resource_usage", f"{name(d.products, u.product_code)}: بيستهلك كام {name(d.resources, u.resource_code)} للوحدة؟", f"{name(d.products, u.product_code)}: how much {name(d.resources, u.resource_code)} per unit?", f"resource_usage.{u.product_code}.{u.resource_code}.qty_per_unit"))
    for g in d.resources:
        if g.capacity is not None and d.products and not any(u.resource_code == g.code for u in d.resource_usage):
            qs.append(_q("resource_usage", f"{g.name or g.code}: كل منتج بيستهلك منه كام للوحدة؟ (مثلاً '{name(d.products, d.products[0].code)} يستهلك 0.5 {g.unit} {g.name or g.code}')",
                         f"{g.name or g.code}: how much does each product consume per unit? (e.g. '{name(d.products, d.products[0].code)} uses 0.5 {g.unit} {g.name or g.code}')", f"resource_usage.{g.code}"))
    if industry and not d.resources and not d.resources_declined and d.products:
        rec = ", ".join(f"{r['name']} ({r['unit']})" for r in industry["recommended_resources"])
        qs.append(_q("resources", f"غير الماكينات، فيه حدود أسبوعية تانية زي: {rec}؟ اكتبها مع الحد والتكلفة، أو قول «مفيش حدود».",
                     f"Besides the machines, do you have weekly limits such as: {rec}? Write them with the limit and cost, or say 'no limits'.", "resources", optional=True))
    for r in d.regions:
        if r.transport_capacity is None:
            qs.append(_q("transport", f"منطقة {r.name or r.code}: أقصى عدد وحدات تقدر تشحنها في الفترة؟ (لو مفيش حد قول رقم كبير)", f"Region {r.name or r.code}: maximum units you can ship per {d.horizon}? (say a large number if unlimited)", f"regions.{r.code}.transport_capacity"))
    if d.budget is None:
        qs.append(_q("budget", "الميزانية المتاحة للفترة دي كام (وبأنهي عملة)؟", f"What budget is available for this {d.horizon} (and in which currency)?", "budget"))
    if not d.template:
        qs.append(_q("template", "عايز تقرر إيه: أعلى ربح، أقل تكلفة، أكبر إنتاج، ولا هل أقدر أغطي كل الطلب بالميزانية؟", "What do you want to decide: maximum profit, lowest cost, maximum output, or whether all demand can be met within budget?", "template"))
    for q in qs:
        q.update(_industry_hint(industry, q["field"]))
    required = [q for q in qs if not q.get("optional")]
    assumptions = list(d.assumptions)
    for g in d.resources:
        if g.cost_per_unit is None: assumptions.append(f"{g.name or g.code}: cost per {g.unit} not stated — assumed 0 (only the capacity limit applies)")
    if industry and d.resources_declined: assumptions.append(f"Owner stated there are no labour/energy/tank limits beyond the machines — model has no resource constraints")
    for k in d.materials:
        if k.stock is None: assumptions.append(f"{k.name or k.code}: stock on hand not stated — assumed 0")
    for x in d.demand:
        if x.ship_cost is None: assumptions.append(f"{name(d.products, x.product_code)} → {x.region_code}: shipping cost per unit not stated — assumed 0")
    if not d.demand_policy: assumptions.append("Demand policy not stated — assumed shortage_allowed (serve what is profitable); change it in Review")
    if not d.currency: assumptions.append("Currency not stated — factory currency will be used")
    counts = {"products": len(d.products), "machines": len(d.machines), "materials": len(d.materials), "regions": len(d.regions), "routes": len(d.routes), "bom": len(d.bom), "demand": len(d.demand),
              "resources": len(d.resources), "resource_usage": len(d.resource_usage), "budget": 1 if d.budget is not None else 0}
    warnings = _sanity_warnings(d, industry)
    return {"questions": qs, "missing_count": len(required), "optional_count": len(qs) - len(required), "complete": not required,
            "assumptions": list(dict.fromkeys(assumptions)), "warnings": warnings, "counts": counts}


def _industry_hint(industry: dict | None, field: str) -> dict:
    if not industry: return {}
    h = (industry.get("suggestions") or {}).get(field)
    return {"hint_en": h["en"], "hint_ar": h["ar"]} if h else {}


def _sanity_warnings(d: FactoryDraft, industry: dict | None) -> list[dict]:
    """Values far outside the industry's typical range -> a warning the owner sees. Values are NEVER changed."""
    if not industry: return []
    out = []
    sane = industry.get("sanity") or {}
    def chk(key, value, label):
        if key in sane and value is not None:
            lo, hi, unit, note = sane[key]
            if not (lo <= value <= hi):
                out.append({"field": key, "item": label, "value": value, "expected": f"{lo:g}–{hi:g} {unit}", "note_en": note["en"], "note_ar": note["ar"]})
    for x in d.demand: chk("price", x.price, x.product_code)
    for r in d.routes: chk("route_time", r.time_per_unit, f"{r.product_code}@{r.machine_code}")
    for m in d.machines: chk("machine_capacity", m.capacity_hours, m.code)
    return out


# ------------------------------------------------------------------------------------- answers & rows
def set_path(d: FactoryDraft, path: str, value) -> FactoryDraft:
    """Apply one answer by path (as produced by completeness): 'machines.MIX.capacity_hours', 'budget', ..."""
    parts = path.split(".")
    num = lambda v: float(str(v).translate(_AR_DIGITS).replace(",", "")) if v not in (None, "") else None
    if parts[0] == "budget": d.budget = num(value)
    elif parts[0] == "template": d.template = value if value in TEMPLATES else d.template
    elif parts[0] == "demand_policy": d.demand_policy = value
    elif parts[0] == "resources" and len(parts) == 1:
        if str(value).strip().lower() in ("no", "none", "no limits", "skip", "لا", "مفيش", "مفيش حدود", "لا يوجد"): d.resources_declined = True
    elif parts[0] == "resources" and len(parts) == 3:
        for x in d.resources:
            if x.code == parts[1]: setattr(x, parts[2], num(value) if parts[2] not in ("name", "unit") else value)
    elif parts[0] == "resource_usage" and len(parts) == 4:
        for x in d.resource_usage:
            if (x.product_code, x.resource_code) == (parts[1], parts[2]): setattr(x, parts[3], num(value))
    elif parts[0] in ("machines", "materials", "regions", "products") and len(parts) == 3:
        for x in getattr(d, parts[0]):
            if x.code == parts[1]:
                setattr(x, parts[2], num(value) if parts[2] not in ("name", "unit") else value)
    elif parts[0] == "routes" and len(parts) == 4:
        for x in d.routes:
            if (x.product_code, x.machine_code) == (parts[1], parts[2]): setattr(x, parts[3], num(value))
    elif parts[0] == "bom" and len(parts) == 4:
        for x in d.bom:
            if (x.product_code, x.material_code) == (parts[1], parts[2]): setattr(x, parts[3], num(value))
    elif parts[0] == "demand" and len(parts) == 4:
        for x in d.demand:
            if (x.product_code, x.region_code) == (parts[1], parts[2]): setattr(x, parts[3], num(value))
    return d


def to_rows(d: FactoryDraft) -> dict[str, list[dict]]:
    """Rows in the exact shape of backend/app/schemas/factory_data.py (nulls become 0 only where completeness allows it)."""
    big = 1e9
    return {
        "products": [{"code": p.code, "name": p.name or p.code, "unit": p.unit or "unit"} for p in d.products],
        "machines": [{"code": m.code, "name": m.name or m.code, "capacity_hours": m.capacity_hours} for m in d.machines],
        "materials": [{"code": k.code, "name": k.name or k.code, "unit": k.unit or "unit", "purchase_cost": k.purchase_cost, "purchase_limit": k.purchase_limit if k.purchase_limit is not None else big} for k in d.materials],
        "regions": [{"code": r.code, "name": r.name or r.code, "transport_capacity": r.transport_capacity if r.transport_capacity is not None else big} for r in d.regions],
        "routes": [{"product_code": r.product_code, "machine_code": r.machine_code, "time_per_unit": r.time_per_unit, "cost_per_unit": r.cost_per_unit if r.cost_per_unit is not None else 0.0} for r in d.routes],
        "bom": [{"product_code": b.product_code, "material_code": b.material_code, "qty_per_unit": b.qty_per_unit} for b in d.bom],
        "resources": [{"code": g.code, "name": g.name or g.code, "unit": g.unit or "h", "capacity": g.capacity, "cost_per_unit": g.cost_per_unit or 0.0} for g in d.resources],
        "resource_usage": [{"product_code": u.product_code, "resource_code": u.resource_code, "qty_per_unit": u.qty_per_unit} for u in d.resource_usage],
        "inventory": [{"item_type": "material", "item_code": k.code, "quantity": k.stock} for k in d.materials if k.stock],
        "demand": [{"product_code": x.product_code, "region_code": x.region_code, "quantity": x.quantity, "price": x.price, "ship_cost": x.ship_cost or 0.0} for x in d.demand],
        "budget": [{"horizon": d.horizon or "week", "amount": d.budget}] if d.budget is not None else [],
    }


def validate_rows(rows: dict[str, list[dict]]) -> list[dict]:
    """Same per-row validation as the import, without a database. Returns [{entity,row,field,issue}]."""
    from app.schemas import factory_data as fd
    schemas = {"products": fd.ProductRow, "machines": fd.MachineRow, "materials": fd.MaterialRow, "regions": fd.RegionRow, "routes": fd.RouteRow,
               "bom": fd.BomRow, "inventory": fd.InventoryRow, "demand": fd.DemandRow, "budget": fd.BudgetRow,
               "resources": fd.ResourceRow, "resource_usage": fd.ResourceUsageRow}
    errors = []
    codes = {e: {r["code"] for r in rows.get(e, [])} for e in ("products", "machines", "materials", "regions", "resources")}
    refs = {"routes": [("product_code", "products"), ("machine_code", "machines")], "bom": [("product_code", "products"), ("material_code", "materials")],
            "demand": [("product_code", "products"), ("region_code", "regions")], "resource_usage": [("product_code", "products"), ("resource_code", "resources")]}
    for entity, lst in rows.items():
        for i, row in enumerate(lst, start=1):
            try:
                schemas[entity].model_validate(row)
            except ValidationError as exc:
                for e in exc.errors():
                    errors.append({"entity": entity, "row": i, "field": ".".join(str(x) for x in e["loc"]), "issue": e["msg"]})
            for field, target in refs.get(entity, []):
                if row.get(field) not in codes[target]:
                    errors.append({"entity": entity, "row": i, "field": field, "issue": f"unknown code '{row.get(field)}'"})
            if entity == "inventory" and row.get("item_code") not in codes["materials"]:
                errors.append({"entity": entity, "row": i, "field": "item_code", "issue": f"unknown code '{row.get('item_code')}'"})
    return errors


def summary_text(d: FactoryDraft, comp: dict, lang: str) -> str:
    c = comp["counts"]
    if lang == "ar":
        head = f"فهمت من كلامك: {c['products']} منتج، {c['machines']} ماكينة، {c['materials']} خامة، {c['routes']} مسار تصنيع، {c['bom']} سطر مكونات، {c['demand']} سطر طلب" + (f"، {c['resources']} مورد مشترك" if c['resources'] else "") + (f"، ميزانية {d.budget:,.0f} {d.currency}".rstrip() if d.budget is not None else "") + "."
        if comp["complete"]:
            return head + " كل المطلوب موجود — راجع الجداول على اليمين، عدّل أي رقم، ثم اضغط «احفظ وشغّل». أنا ما بحسبش الحل؛ المحرك الرياضي هو اللي بيحل بعد تأكيدك."
        return head + f" ناقصني {comp['missing_count']} معلومة عشان أقدر أبني النموذج — جاوب على الأسئلة أو اكتبها في رسالة. مش هفترض أي رقم من عندي."
    head = f"Understood so far: {c['products']} product(s), {c['machines']} machine(s), {c['materials']} material(s), {c['routes']} route(s), {c['bom']} BOM line(s), {c['demand']} demand line(s)" + (f", {c['resources']} shared resource(s)" if c['resources'] else "") + (f", budget {d.budget:,.0f} {d.currency}".rstrip() if d.budget is not None else "") + "."
    if comp["complete"]:
        return head + " Everything required is present — review the tables on the right, edit any number, then press “Save & run”. I do not compute the plan; the optimizer does, after your confirmation."
    return head + f" I still need {comp['missing_count']} item(s) to build the model — answer the questions or write them in a message. I will not assume any number."
