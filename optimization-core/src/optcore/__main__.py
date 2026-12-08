"""Command-line interface.

    python -m optcore solve      input.json [--method auto|ortools|baseline] [--out result.json]
    python -m optcore validate   input.json result.json
    python -m optcore diagnose   input.json
    python -m optcore sensitivity input.json
    python -m optcore compare    input.json            # baseline vs optimized side by side
    python -m optcore sweep      input.json --field budget --values 400000 500000 600000
"""
from __future__ import annotations
import argparse, json, sys
from . import solve_optimization, validate, diagnose, sensitivity, OptimizationResult, ORTOOLS_AVAILABLE
from .sensitivity import scenario_sweep


def _load(p): return json.load(open(p, encoding="utf-8"))


def _print_result(res: OptimizationResult):
    f = res.financials
    print(f"status={res.status}  method={res.method}  backend={res.solver_backend}  time={res.solve_time_ms} ms")
    print(f"profit={f.profit:,.2f}  revenue={f.revenue:,.2f}  cash={f.cash_spent:,.2f} ({f.budget_used_pct}% of budget)")
    if res.production_plan:
        print("production:", ", ".join(f"{l.product}@{l.machine}={l.quantity:g}" for l in res.production_plan if l.quantity > 0))
        print("purchases :", ", ".join(f"{m.material}={m.purchased:g}" for m in res.material_usage))
        print("unmet     :", ", ".join(f"{s.product}->{s.region}={s.unmet:g}" for s in res.shipments if s.unmet > 0) or "none")
        print("utilization:", ", ".join(f"{u.machine}={u.pct}%" for u in res.utilization))
        print("binding   :", ", ".join(res.binding_constraints) or "none")
        bad = [c.name for c in res.constraint_checks if not c.ok]
        print("validator :", "all %d checks OK" % len(res.constraint_checks) if not bad else "VIOLATED " + ", ".join(bad))
    for w in res.warnings: print("warning   :", w)
    if res.status == "INFEASIBLE":
        for s in res.diagnostics.get("summary", []): print("diagnosis :", s)
        print("hint      :", res.diagnostics.get("hint"))
    if res.error: print("error     :", res.error)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="optcore"); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("solve"); s.add_argument("input"); s.add_argument("--method", default="auto"); s.add_argument("--out")
    v = sub.add_parser("validate"); v.add_argument("input"); v.add_argument("result")
    d = sub.add_parser("diagnose"); d.add_argument("input")
    se = sub.add_parser("sensitivity"); se.add_argument("input")
    c = sub.add_parser("compare"); c.add_argument("input")
    sw = sub.add_parser("sweep"); sw.add_argument("input"); sw.add_argument("--field", default="budget"); sw.add_argument("--values", nargs="+", type=float, required=True)
    a = ap.parse_args(argv)
    print("ortools available:", ORTOOLS_AVAILABLE)
    if a.cmd == "solve":
        res = solve_optimization(_load(a.input), method=a.method); _print_result(res)
        if a.out: json.dump(res.model_dump(), open(a.out, "w"), indent=2); print("written", a.out)
    elif a.cmd == "validate":
        rows = validate(_load(a.input), OptimizationResult.model_validate(_load(a.result)))
        for r in rows: print(f"{'OK ' if r.ok else 'BAD'} {r.name:24s} {r.lhs:>12.3f} {r.op} {r.rhs:<12.3f} slack={r.slack:.3f}")
        sys.exit(0 if all(r.ok for r in rows) else 1)
    elif a.cmd == "diagnose":
        for s_ in diagnose(_load(a.input))["summary"]: print("-", s_)
    elif a.cmd == "sensitivity":
        out = sensitivity(_load(a.input)); print("LP objective:", out["lp_objective"]); print(out["note"])
        for k, v_ in out["shadow_prices"].items(): print(f"  {k:24s} {v_:>10.4f}")
    elif a.cmd == "compare":
        base = solve_optimization(_load(a.input), method="baseline"); opt = solve_optimization(_load(a.input))
        print(f"{'metric':22s}{'baseline':>14s}{'optimized':>14s}{'delta':>12s}")
        for k in ["profit", "revenue", "cash_spent", "shortage_penalty", "budget_used_pct"]:
            b, o = getattr(base.financials, k), getattr(opt.financials, k); print(f"{k:22s}{b:>14,.2f}{o:>14,.2f}{o - b:>12,.2f}")
        print(f"{'status':22s}{base.status:>14s}{opt.status:>14s}")
    elif a.cmd == "sweep":
        for row in scenario_sweep(_load(a.input), a.field, a.values): print(row)


if __name__ == "__main__":
    main()
