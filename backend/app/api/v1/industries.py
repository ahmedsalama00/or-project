"""Industry workspaces catalogue.

    GET /api/v1/industries            -> cards for the landing page (perfume, steel, + disabled custom)
    GET /api/v1/industries/{id}       -> full profile: description, how the business is modelled, entity labels/why/hints,
                                         constraints and objectives in domain words, real problems, example prompts,
                                         recommended resources, sanity ranges, demo story
"""
from fastapi import APIRouter, HTTPException

from app import industries

router = APIRouter(prefix="/api/v1/industries", tags=["industries"])


@router.get("")
def list_industries():
    return industries.catalogue()


@router.get("/{industry_id}")
def get_industry(industry_id: str):
    p = industries.get(industry_id)
    if p is None:
        if industry_id == "custom":
            return industries.CUSTOM
        raise HTTPException(404, f"Unknown industry '{industry_id}'")
    return industries.public(p)
