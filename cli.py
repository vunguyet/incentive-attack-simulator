#!/usr/bin/env python3
"""CLI + static HTML dashboard for the Incentive Attack Simulator."""
import argparse
import html
import json

from simulator import run_all


def render_dashboard(results: dict) -> str:
    rows = ""
    for name, r in results["scenarios"].items():
        d = r["deviation"]
        anomalies = "<br>".join(html.escape(a) for a in r["anomalies"]) or "none"
        rows += (f"<tr><td>{html.escape(name)}</td><td>{d['l1_emission_shift']}</td>"
                 f"<td>{d['max_miner_gain']}</td><td>{r['attacker_emission']}</td>"
                 f"<td>{anomalies}</td></tr>")
    tips = "".join(f"<li>{html.escape(t)}</li>" for t in results["suggestions"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Incentive Attack Simulator</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;background:#0d1117;color:#e6edf3}}
table{{border-collapse:collapse}}td,th{{border:1px solid #30363d;padding:.5rem .8rem}}
th{{background:#161b22}}</style></head><body>
<h1>Incentive Attack Simulator</h1>
<p>Yuma-Consensus-style local simulation, kappa={results['kappa']}.
Baseline top-5 miner emission: {results['baseline_top5']} (of 100).</p>
<table><tr><th>Scenario</th><th>Emission shift (L1)</th><th>Max miner gain</th>
<th>Attacker emission</th><th>Anomalies detected</th></tr>{rows}</table>
<h2>Hyperparameter suggestions</h2><ul>{tips}</ul>
</body></html>"""


def main():
    p = argparse.ArgumentParser(description="Incentive Attack Simulator")
    p.add_argument("--kappa", type=float, default=0.5)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--json", action="store_true")
    p.add_argument("--dashboard", metavar="PATH", help="write static HTML dashboard")
    args = p.parse_args()
    results = run_all(kappa=args.kappa, seed=args.seed)
    if args.dashboard:
        with open(args.dashboard, "w") as f:
            f.write(render_dashboard(results))
        print(f"dashboard written to {args.dashboard}")
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for name, r in results["scenarios"].items():
            print(f"{name:16s} shift={r['deviation']['l1_emission_shift']:7.2f} "
                  f"attacker_emission={r['attacker_emission']:6.2f} "
                  f"anomalies={len(r['anomalies'])}")
        for t in results["suggestions"]:
            print("tip:", t)


if __name__ == "__main__":
    main()
