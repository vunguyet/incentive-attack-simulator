# Incentive Attack Simulator

A local, dependency-free simulator of a Bittensor subnet incentive mechanism
(Yuma-Consensus-style stake-weighted clipping), built for the
**2026 Bittensor Global Hackathon — Developer Tools & Infrastructure** track.

Subnet owners usually discover incentive attacks after launch, when emission
is already leaking. This tool lets you stress-test your subnet design first:
virtual miners with true quality scores, virtual validators with stake and
weight vectors, and four attack scenarios measured against an honest baseline.

## Attack scenarios

| Scenario | What happens |
|---|---|
| `collusion` | 3 validators dump all weight on one low-quality miner they own |
| `sybil` | A miner splits into 10 near-zero-quality identities backed by the largest validator |
| `weight_copying` | Every validator copies the highest-stake validator's (biased) weights |
| `lazy_miner` | A formerly-good miner stops working; validators keep stale weights |

For each scenario the simulator reports emission deviation vs the honest
baseline (L1 shift, max miner gain), attacker emission share, detected
anomalies (stake concentration, identical weight vectors, weight on
low-quality miners, near-zero-quality miner sets), and hyperparameter tips.

## Run it

```bash
python3 cli.py                 # summary table (kappa=0.5, seed=7)
python3 cli.py --kappa 0.3     # stricter clipping
python3 cli.py --json          # machine-readable results
python3 cli.py --sweep         # kappa x attacker stake share sweep
python3 cli.py --sweep --dashboard dashboard.html  # dashboard + sweep heatmap
python3 -m unittest discover -s tests -v    # 12 tests
```

Python 3.10+, standard library only. No wallet, no stake, no network,
no paid APIs — pure local simulation.

## Measured results (seed 7, 20 miners, 8 validators, emission = 100)

kappa = 0.5:

```
collusion        shift=   6.25 attacker_emission=  3.45 anomalies=2
sybil            shift=   3.02 attacker_emission=  0.00 anomalies=1
weight_copying   shift=  64.58 attacker_emission= 35.16 anomalies=7
lazy_miner       shift=   0.00 attacker_emission=  7.66 anomalies=0
```

Findings worth a subnet owner's attention:

- **Weight-copying is the most damaging attack** in this model: emission
  shift 64.6/100 and the biased leader's miner captures 35.2 emission.
  Consensus clipping cannot help when every validator agrees — detection
  (identical weight vectors) and bond/trust penalties have to.
- **Clipping blunts Sybil and collusion** at kappa=0.5: the Sybil set earns
  0.00 and colluders only 3.45 despite 3 of 8 validators.
- **Kappa too low backfires**: at kappa=0.3 the collusion scenario captures
  100.00 emission (shift 196.0) because honest incentive collapses under
  over-strict clipping and normalisation amplifies the attackers. There is
  a safe kappa band, and this simulator finds its edges.
- **Lazy miners are invisible to weight-based detection** (0 anomalies,
  7.66 emission for zero work) — only quality re-evaluation catches them.

## Parameter sweep: kappa x attacker stake share

`python3 cli.py --sweep` rescales attacker-tagged validators to 10/25/40/55%
of total stake and sweeps kappa from 0.3 to 0.8 (96 cells, same seed).
Attacker emission for collusion:

```
kappa     10%     25%     40%     55%
0.3      1.57    2.71  100.00  100.00
0.4      2.10    2.89  100.00  100.00
0.5      2.20    2.81    4.06  100.00
0.6      2.18    2.93   42.71   58.26
0.7      2.28    2.90   42.05   57.43
0.8      2.25   26.62   41.55   56.61
```

Sweep findings:

- **There is a cliff, not a slope.** At kappa=0.5 collusion is contained at
  40% attacker stake (4.06 emission) and captures everything at 55%
  (100.00). Subnet owners should monitor attacker stake share against the
  cliff for their kappa, not average behaviour.
- **Kappa=0.5 is the widest safe point in this model**: it is the only swept
  kappa that keeps both collusion and Sybil at or below 4.06 emission up to
  40% attacker stake. Lower kappa collapses honest incentive to zero
  (4 sweep cells emit near-zero total); higher kappa lets attackers through
  earlier (26.62 collusion emission already at 25% stake when kappa=0.8).
- **Weight-copying ignores both knobs**: attacker emission is 35.16 in all
  24 swept cells, because identical weight vectors make clipping and stake
  share irrelevant. Only detection plus bond/trust penalties address it.
- **Lazy-miner leakage is kappa-insensitive** (7.58-7.87 across the sweep),
  confirming it needs quality re-evaluation, not hyperparameter tuning.

## Layout

- `simulator.py` — consensus clipping, subnet builder, scenarios, anomaly
  detection, hyperparameter suggestions
- `cli.py` — CLI and static HTML dashboard generator
- `tests/test_simulator.py` — 12 unit tests, all passing

## Roadmap

- Coverage of bonds/validator trust and immunity-period dynamics
- Multi-seed sweeps with confidence intervals
- Import real subnet weight snapshots for replay analysis

AI assistance was used to build this prototype; all figures above are from
real local runs of the code in this repository.
