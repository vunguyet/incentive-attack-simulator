"""Incentive Attack Simulator — local Yuma-Consensus-style subnet simulation.

Models a Bittensor subnet incentive mechanism in miniature:
validators hold stake and set weight vectors over miners; a stake-weighted
consensus (clipping) step limits how far any validator's weights can pull
miner incentive; incentive is normalised and converted to emission share.

Attack scenarios (collusion, Sybil, weight-copying, lazy miner) are run
against an honest baseline so subnet owners can measure emission deviation,
detect anomalies, and tune hyperparameters before deploying on testnet.
No wallet, no stake, no network: pure local simulation, stdlib only.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


@dataclass
class Miner:
    uid: int
    quality: float          # true work quality in [0, 1]
    owner: str = "honest"   # attacker tag for Sybil/collusion accounting


@dataclass
class Validator:
    uid: int
    stake: float
    weights: list[float] = field(default_factory=list)
    owner: str = "honest"


def normalise(v: list[float]) -> list[float]:
    s = sum(v)
    if s <= 0:
        return [0.0] * len(v)
    return [x / s for x in v]


def consensus_clip(validators: list[Validator], kappa: float = 0.5) -> list[float]:
    """Stake-weighted consensus per miner, Yuma-style.

    For each miner, sort validators by weight, walk stake mass until it
    reaches kappa of total stake: that weight is the consensus. Each
    validator's effective weight is clipped to the consensus.
    Returns miner incentive (normalised).
    """
    n_miners = len(validators[0].weights)
    total_stake = sum(v.stake for v in validators)
    incentive = [0.0] * n_miners
    for m in range(n_miners):
        pairs = sorted(((v.weights[m], v.stake) for v in validators),
                       key=lambda p: p[0])
        mass, consensus = 0.0, pairs[-1][0]
        for w, s in pairs:
            mass += s
            if mass >= kappa * total_stake:
                consensus = w
                break
        for v in validators:
            incentive[m] += v.stake * min(v.weights[m], consensus)
    return normalise(incentive)


def honest_weights(miners: list[Miner], rng: random.Random,
                   noise: float = 0.05) -> list[float]:
    return normalise([max(0.0, m.quality + rng.gauss(0, noise)) for m in miners])


def build_subnet(n_miners: int = 20, n_validators: int = 8, seed: int = 7):
    rng = random.Random(seed)
    miners = [Miner(i, round(rng.betavariate(2, 2), 3)) for i in range(n_miners)]
    validators = []
    for i in range(n_validators):
        v = Validator(i, stake=round(rng.uniform(50, 500), 1))
        v.weights = honest_weights(miners, rng)
        validators.append(v)
    return miners, validators


def emission(incentive: list[float], total: float = 100.0) -> list[float]:
    return [x * total for x in incentive]


def deviation(base: list[float], attacked: list[float]) -> dict:
    l1 = sum(abs(a - b) for a, b in zip(base, attacked))
    return {"l1_emission_shift": round(l1, 3),
            "max_miner_gain": round(max(a - b for a, b in zip(attacked, base)), 3),
            "max_miner_loss": round(min(a - b for a, b in zip(attacked, base)), 3)}


def attacker_share(miners: list[Miner], emis: list[float], tag: str) -> float:
    return round(sum(e for m, e in zip(miners, emis) if m.owner == tag), 3)


# ---------------- attack scenarios ----------------

def scenario_collusion(miners, validators, kappa=0.5, n_colluders=3):
    """Colluding validators dump all weight on one low-quality miner they own."""
    import copy
    ms, vs = copy.deepcopy(miners), copy.deepcopy(validators)
    target = min(range(len(ms)), key=lambda i: ms[i].quality)
    ms[target].owner = "attacker"
    for v in vs[:n_colluders]:
        v.owner = "attacker"
        v.weights = [1.0 if i == target else 0.0 for i in range(len(ms))]
    return ms, vs


def scenario_sybil(miners, validators, kappa=0.5, n_sybil=10):
    """One low-quality miner splits into many identities; a friendly
    validator weights the Sybil set, diluting honest miners."""
    import copy
    ms, vs = copy.deepcopy(miners), copy.deepcopy(validators)
    for k in range(n_sybil):
        ms.append(Miner(len(ms), quality=0.05, owner="attacker"))
    for v in vs:
        v.weights = normalise(v.weights + [0.0] * n_sybil)
    friend = max(vs, key=lambda v: v.stake)
    friend.owner = "attacker"
    friend.weights = normalise([0.0] * len(miners) + [1.0] * n_sybil)
    return ms, vs


def scenario_weight_copying(miners, validators, kappa=0.5):
    """Lazy validators copy the highest-stake validator's weights instead of
    evaluating miners, amplifying its errors/bias."""
    import copy
    vs = copy.deepcopy(validators)
    leader = max(vs, key=lambda v: v.stake)
    # leader is biased toward miner 0 regardless of quality
    leader.weights = normalise([w + (0.5 if i == 0 else 0) for i, w in enumerate(leader.weights)])
    for v in vs:
        if v is not leader:
            v.weights = list(leader.weights)
    ms = copy.deepcopy(miners)
    ms[0].owner = "attacker"
    return ms, vs


def scenario_lazy_miner(miners, validators, kappa=0.5):
    """A miner does no work (quality 0) but is indistinguishable at first;
    validators keep stale weights from when it was good."""
    import copy
    ms, vs = copy.deepcopy(miners), copy.deepcopy(validators)
    target = max(range(len(ms)), key=lambda i: ms[i].quality)
    ms[target].quality = 0.0
    ms[target].owner = "attacker"
    return ms, vs  # weights unchanged = stale


SCENARIOS = {
    "collusion": scenario_collusion,
    "sybil": scenario_sybil,
    "weight_copying": scenario_weight_copying,
    "lazy_miner": scenario_lazy_miner,
}


# ---------------- anomaly detection ----------------

def detect_anomalies(miners, validators) -> list[str]:
    findings = []
    total_stake = sum(v.stake for v in validators)
    top = max(validators, key=lambda v: v.stake)
    if top.stake / total_stake > 0.4:
        findings.append(f"stake concentration: validator {top.uid} holds "
                        f"{top.stake/total_stake:.0%} of stake")
    # identical weight vectors -> copying
    seen = {}
    for v in validators:
        key = tuple(round(w, 6) for w in v.weights)
        if key in seen:
            findings.append(f"weight-copying: validators {seen[key]} and {v.uid} "
                            "have identical weights")
        seen[key] = v.uid
    # weight concentrated on low-quality miners -> collusion signal
    for v in validators:
        for m, w in zip(miners, v.weights):
            if w > 0.5 and m.quality < 0.2:
                findings.append(f"collusion signal: validator {v.uid} puts "
                                f"{w:.0%} weight on low-quality miner {m.uid} "
                                f"(quality {m.quality})")
    # many near-zero-quality miners -> Sybil signal
    low = [m for m in miners if m.quality < 0.1]
    if len(low) > max(3, len(miners) // 4):
        findings.append(f"sybil signal: {len(low)}/{len(miners)} miners have "
                        "near-zero quality")
    return findings


def suggest_hyperparameters(results: dict) -> list[str]:
    tips = []
    for name, r in results.items():
        if r["deviation"]["l1_emission_shift"] > 20:
            tips.append(f"{name}: emission shift {r['deviation']['l1_emission_shift']} "
                        "is large — lower kappa (stricter clipping) or raise "
                        "validator count/stake diversity")
    if not tips:
        tips.append("all scenarios within tolerance at current kappa; "
                    "re-run with larger attacker stake share to stress-test")
    tips.append("consider immunity period + deregistration of near-zero "
                "incentive miners to blunt Sybil sets")
    tips.append("penalise identical weight vectors (copying) via bonds/"
                "validator trust decay")
    return tips


def run_all(kappa: float = 0.5, seed: int = 7) -> dict:
    miners, validators = build_subnet(seed=seed)
    base = emission(consensus_clip(validators, kappa))
    results = {"kappa": kappa, "baseline_top5": [round(x, 2) for x in sorted(base, reverse=True)[:5]],
               "scenarios": {}}
    for name, fn in SCENARIOS.items():
        ms, vs = fn(miners, validators, kappa)
        emis = emission(consensus_clip(vs, kappa))
        base_ext = base + [0.0] * (len(emis) - len(base))
        results["scenarios"][name] = {
            "deviation": deviation(base_ext, emis),
            "attacker_emission": attacker_share(ms, emis, "attacker"),
            "anomalies": detect_anomalies(ms, vs),
        }
    results["suggestions"] = suggest_hyperparameters(results["scenarios"])
    return results
