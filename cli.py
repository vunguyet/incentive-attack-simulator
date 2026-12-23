#!/usr/bin/env python3
"""CLI + static HTML dashboard for the Incentive Attack Simulator."""
import argparse
import html
import json

from simulator import parameter_sweep, run_all, sweep_summary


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


def render_sweep_table(sweep: dict, scenario: str = "collusion") -> str:
    """Attacker-emission heatmap (kappa rows x stake-share columns)."""
    head = "".join(f"<th>{share:.0%}</th>" for share in sweep["attacker_shares"])
    rows = ""
    for kappa in sweep["kappas"]:
        cells = ""
        for share in sweep["attacker_shares"]:
            row = next(r for r in sweep["rows"]
                       if r["scenario"] == scenario and r["kappa"] == kappa
                       and r["attacker_stake_share_target"] == share)
            value = row["attacker_emission"]
            shade = min(200, int(value * 2))
            cells += (f'<td style="background:rgb({shade},40,40)">'
                      f"{value:.2f}</td>")
        rows += f"<tr><th>{kappa}</th>{cells}</tr>"
    return (f"<h2>Parameter sweep: {html.escape(scenario)} attacker emission</h2>"
            f"<table><tr><th>kappa \\ attacker stake</th>{head}</tr>{rows}</table>")


def main():
    p = argparse.ArgumentParser(description="Incentive Attack Simulator")
    p.add_argument("--kappa", type=float, default=0.5)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--json", action="store_true")
    p.add_argument("--dashboard", metavar="PATH", help="write static HTML dashboard")
    p.add_argument("--sweep", action="store_true",
                   help="sweep kappa x attacker stake share for all scenarios")
    args = p.parse_args()
    results = run_all(kappa=args.kappa, seed=args.seed)
    sweep = parameter_sweep(seed=args.seed) if args.sweep else None
    if args.dashboard:
        page = render_dashboard(results)
        if sweep:
            page = page.replace("</body></html>",
                                render_sweep_table(sweep) + "</body></html>")
        with open(args.dashboard, "w") as f:
            f.write(page)
        print(f"dashboard written to {args.dashboard}")
    if sweep and not args.json:
        for scenario in ("collusion", "sybil", "weight_copying", "lazy_miner"):
            print(f"\n{scenario}: attacker emission by kappa x attacker stake share")
            print("kappa  " + "  ".join(f"{s:>6.0%}" for s in sweep["attacker_shares"]))
            for kappa in sweep["kappas"]:
                values = [next(r["attacker_emission"] for r in sweep["rows"]
                               if r["scenario"] == scenario and r["kappa"] == kappa
                               and r["attacker_stake_share_target"] == share)
                          for share in sweep["attacker_shares"]]
                print(f"{kappa:<6} " + "  ".join(f"{v:6.2f}" for v in values))
        for tip in sweep_summary(sweep):
            print("sweep:", tip)
    if args.json:
        payload = {"results": results, "sweep": sweep} if sweep else results
        print(json.dumps(payload, indent=2))
    else:
        for name, r in results["scenarios"].items():
            print(f"{name:16s} shift={r['deviation']['l1_emission_shift']:7.2f} "
                  f"attacker_emission={r['attacker_emission']:6.2f} "
                  f"anomalies={len(r['anomalies'])}")
        for t in results["suggestions"]:
            print("tip:", t)


if __name__ == "__main__":
    main()
