"""optcore — deterministic optimization core for the planning system.

Pipeline (see README.md):
    payload (dict) ─► OptimizationInput (schema check) ─► ProblemData ─► solve_mip | solve_heuristic
                   ─► Solution ─► OptimizationResult ─► validator.attach ─► (diagnostics if infeasible)

Public API — this is the whole contract the backend depends on:
    solve_optimization(payload, method="auto") -> OptimizationResult
    solve_baseline(payload)                    -> OptimizationResult
    validate(inp, result)                      -> list[ConstraintCheck]
    diagnose(payload)                          -> dict
    sensitivity(payload)                       -> dict
"""
from __future__ import annotations
from .schemas import OptimizationInput, OptimizationResult, ConstraintCheck
from .data import ProblemData
from .solution import Solution
from .mip import solve_mip, ORTOOLS_AVAILABLE
from .heuristic import solve_heuristic
from . import validator as _validator
from . import diagnostics as _diagnostics
from . import sensitivity as _sensitivity

__all__ = ["solve_optimization", "solve_baseline", "validate", "diagnose", "sensitivity", "TEMPLATES",
           "OptimizationInput", "OptimizationResult", "ProblemData", "ORTOOLS_AVAILABLE", "__version__"]
__version__ = "1.3.0"
MODEL_VERSION = "1.3.0"


def _coerce(payload) -> OptimizationInput:
    return payload if isinstance(payload, OptimizationInput) else OptimizationInput.model_validate(payload)


TEMPLATES = {
    "maximize_profit_v1": "Maximize profit = revenue − conversion − materials − transport − shortage penalty",
    "minimize_cost_v1": "Serve demand at the lowest total cost (conversion + materials + transport + penalty)",
    "maximize_output_v1": "Deliver as many units as possible within capacity, materials, transport and budget",
    "meet_demand_v1": "Can ALL demand be met within the budget? (minimize cost with must_fulfil; INFEASIBLE = no)",
}


def solve_optimization(payload, method: str = "auto") -> OptimizationResult:
    """method = "auto"     : exact MILP with OR-Tools; if ortools is missing → heuristic + explicit warning
                "ortools"  : exact MILP only (status ERROR if ortools missing)
                "baseline" : greedy heuristic (for fair comparison)"""
    inp = _coerce(payload)
    pd = ProblemData.from_input(inp)
    if method == "baseline":
        res, sol = solve_heuristic(pd, "baseline_greedy")
    elif method == "ortools" or ORTOOLS_AVAILABLE:
        res, sol = solve_mip(pd)
    else:
        res, sol = solve_heuristic(pd, "heuristic_fallback")
        res.warnings.insert(0, "OR-Tools is not installed: heuristic fallback used, NOT an optimal plan. pip install ortools")
    res.template = inp.template; res.model_version = MODEL_VERSION
    if sol is not None:
        _validator.attach(pd, sol, res)
    if res.status == "INFEASIBLE":
        res.diagnostics.update(_diagnostics.diagnose(pd))
    return res


def solve_baseline(payload) -> OptimizationResult:
    return solve_optimization(payload, method="baseline")


def validate(inp, result: OptimizationResult) -> list[ConstraintCheck]:
    """Re-check any stored result independently (e.g. in QA, or to prove the validator catches tampering)."""
    pd = ProblemData.from_input(_coerce(inp))
    return _validator.check(pd, Solution.from_result(pd, result))


def diagnose(payload) -> dict:
    return _diagnostics.diagnose(ProblemData.from_input(_coerce(payload)))


def sensitivity(payload) -> dict:
    return _sensitivity.sensitivity(ProblemData.from_input(_coerce(payload)))
