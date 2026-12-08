import io

import pandas as pd
from pydantic import ValidationError

from app.services.data_service import ENTITIES

FIELDS = {k: list(v[0].model_fields) for k, v in ENTITIES.items()}


def _norm(name):
    return str(name).strip().lower().replace(" ", "_")


def read_file(filename, content):
    name = filename.lower()
    if name.endswith(".csv"):
        return pd.read_csv(io.BytesIO(content), dtype=str)
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(content), dtype=str)
    raise ValueError("Only CSV or XLSX files are supported")


def preview(filename, content, entity_type):
    df = read_file(filename, content)
    df.columns = [str(c).strip() for c in df.columns]

    by_norm = {_norm(c): c for c in df.columns}
    mapping = {f: by_norm.get(f) for f in FIELDS[entity_type]}
    schema, _ = ENTITIES[entity_type]

    errors = []
    for field, col in mapping.items():
        if col is None:
            errors.append({"row": 0, "field": field, "issue": "column not found"})

    if not errors:
        for i, rec in enumerate(df.to_dict(orient="records"), start=1):
            row = {}
            for field, col in mapping.items():
                value = rec[col]
                row[field] = None if pd.isna(value) else value
            try:
                schema.model_validate(row)
            except ValidationError as exc:
                for err in exc.errors():
                    errors.append({
                        "row": i,
                        "field": ".".join(str(x) for x in err["loc"]),
                        "issue": err["msg"],
                    })

    head = df.head(10)
    sample = [
        {k: (None if pd.isna(v) else v) for k, v in rec.items()}
        for rec in head.to_dict(orient="records")
    ]
    return {
        "columns": list(df.columns),
        "suggested_mapping": mapping,
        "sample_rows": sample,
        "errors": errors,
    }


def rows_from_file(filename, content, entity_type):
    df = read_file(filename, content)
    df.columns = [str(c).strip() for c in df.columns]

    by_norm = {_norm(c): c for c in df.columns}
    mapping = {f: by_norm.get(f) for f in FIELDS[entity_type]}
    missing = [f for f, c in mapping.items() if c is None]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))

    rows = []
    for rec in df.to_dict(orient="records"):
        rows.append({
            f: (None if pd.isna(rec[c]) else rec[c])
            for f, c in mapping.items()
        })
    return rows