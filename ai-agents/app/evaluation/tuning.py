"""
Learning from repeated simulation (strategy document: "Learning agent - learns from repeated simulations").

Hill climbing over the UtilityAgent weights: perturb the best weights, play many matches against fixed opponents
(rule, default utility, opponent-aware) with the SAME seeds for every candidate, keep a candidate only if its
win rate is higher. The result is saved to data/utility_weights.json and used by the `learned` policy.

    python -m app.evaluation.tuning --budget 200
"""
import argparse
import itertools
import json
import os
import random
import time

from app.agents.utility_agent import DEFAULT_WEIGHTS, UtilityAgent
from app.engine.match import create_match

OPPONENTS = ["rule", "utility", "opponent"]
OUT_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "data", "utility_weights.json")
TUNABLE = ["w_survival", "w_attack", "w_position", "w_threat", "w_cost", "w_close", "w_vuln"]


def win_rate(weights: dict, matches: int, base_seed: int) -> float:
    """Win rate of a UtilityAgent with `weights` seated in every possible position vs the fixed opponents."""
    seatings = list(itertools.permutations(["learner"] + OPPONENTS))
    wins = 0
    for m in range(matches):
        order = list(seatings[m % len(seatings)])
        policies = ["utility" if p == "learner" else p for p in order]
        sim = create_match(policies, seed=base_seed + m)
        idx = order.index("learner")
        fid = f"F{idx + 1}"
        sim.agents[fid] = UtilityAgent(fid, seed=base_seed + m, weights=weights)
        sim.arena.fighters[fid].policy = "learner"
        summary = sim.run()
        wins += 1 if summary["winner_id"] == fid else 0
    return 100.0 * wins / matches


def hill_climb(budget_s: float, matches: int, seed: int = 0) -> tuple[dict, list]:
    rng = random.Random(seed)
    best = {k: DEFAULT_WEIGHTS[k] for k in TUNABLE}
    best_score = win_rate(best, matches, base_seed=100)
    history = [("start", best_score)]
    t0, step = time.time(), 0
    while time.time() - t0 < budget_s:
        step += 1
        cand = dict(best)
        for k in rng.sample(TUNABLE, rng.randint(1, 3)):
            cand[k] = round(max(0.05, cand[k] * rng.uniform(0.6, 1.5)), 3)
        score = win_rate(cand, matches, base_seed=100)
        history.append((step, score))
        if score > best_score:
            best, best_score = cand, score
    return best, history


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=200.0, help="seconds of search")
    ap.add_argument("--matches", type=int, default=72)
    ap.add_argument("--validate", type=int, default=240)
    a = ap.parse_args()
    best, hist = hill_climb(a.budget, a.matches)
    default = {k: DEFAULT_WEIGHTS[k] for k in TUNABLE}
    learned_val = win_rate(best, a.validate, base_seed=90000)
    default_val = win_rate(default, a.validate, base_seed=90000)
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    result = {"weights": best, "train_win_rate": max(s for _, s in hist), "candidates_tried": len(hist),
              "validation_matches": a.validate, "validation_learned_%": round(learned_val, 1),
              "validation_default_%": round(default_val, 1)}
    print(json.dumps(result, indent=2))
    if learned_val > default_val:
        with open(OUT_FILE, "w") as fh:
            json.dump(best, fh, indent=2)
        with open(OUT_FILE.replace(".json", "_report.json"), "w") as fh:
            json.dump(result, fh, indent=2)
        print("saved", os.path.abspath(OUT_FILE))
    else:
        print("learned weights did NOT beat the defaults on held-out seeds -> not saved")


if __name__ == "__main__":
    main()
