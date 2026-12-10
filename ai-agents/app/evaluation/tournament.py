"""
Headless policy comparison (strategy document section 9).
    python -m app.evaluation.tournament --matches 240

Every seating permutation of the policies is used equally often (plain rotation would keep the same neighbours
for every agent and bias a free-for-all). Same seeds => same numbers.
"""
import argparse
import csv
import itertools
import os
from collections import defaultdict

from app.engine.match import create_match


def run_match(policies: list[str], seed: int) -> dict:
    sim = create_match(policies, seed=seed)
    return sim.run()


def tournament(policies: list[str], matches: int, base_seed: int = 1) -> dict[str, dict]:
    perms = list(itertools.permutations(policies))
    acc: dict[str, dict] = defaultdict(lambda: defaultdict(float))
    for m in range(matches):
        order = list(perms[m % len(perms)])
        res = run_match(order, base_seed + m)
        for f in res["fighters"]:
            s = acc[f["policy"]]
            s["fights"] += 1
            s["wins"] += 1 if res["winner_id"] == f["id"] else 0
            s["survival"] += f["survival_time"]
            s["dealt"] += f["damage_dealt"]
            s["taken"] += f["damage_taken"]
            s["kills"] += f["kills"]
            s["actions"] += f["actions"]
            s["invalid"] += f["invalid_actions"]
            s["ms"] += f["decision_ms"] * f["actions"]
    out = {}
    for pol, s in acc.items():
        n = s["fights"]
        out[pol] = {
            "fights": int(n),
            "win_rate_%": round(100 * s["wins"] / n, 1),
            "avg_survival_s": round(s["survival"] / n, 1),
            "avg_damage_dealt": round(s["dealt"] / n, 1),
            "avg_damage_received": round(s["taken"] / n, 1),
            "avg_eliminations": round(s["kills"] / n, 2),
            "invalid_action_%": round(100 * s["invalid"] / max(1, s["actions"]), 2),
            "decision_ms": round(s["ms"] / max(1, s["actions"]), 4),
        }
    return out


def repeatability(policies: list[str], seed: int = 7) -> bool:
    """Same seed must reproduce the same match exactly."""
    a, b = run_match(policies, seed), run_match(policies, seed)
    strip = lambda r: {k: v for k, v in r.items() if k != "fighters"} | {
        "f": [{k: v for k, v in f.items() if k != "decision_ms"} for f in r["fighters"]]}
    return strip(a) == strip(b)


def to_markdown(res: dict[str, dict]) -> str:
    cols = ["policy"] + list(next(iter(res.values())).keys())
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for pol, r in sorted(res.items(), key=lambda kv: -kv[1]["win_rate_%"]):
        lines.append("| " + " | ".join([pol] + [str(v) for v in r.values()]) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--matches", type=int, default=240)
    ap.add_argument("--policies", nargs="+", default=["random", "rule", "utility", "opponent"])
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    res = tournament(a.policies, a.matches)
    os.makedirs(a.out, exist_ok=True)
    cols = ["policy"] + list(next(iter(res.values())).keys())
    with open(os.path.join(a.out, "tournament.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for pol, r in res.items():
            w.writerow([pol] + list(r.values()))
    md = to_markdown(res)
    ok = repeatability(a.policies)
    with open(os.path.join(a.out, "tournament.md"), "w") as fh:
        fh.write(f"# Tournament ({a.matches} matches, all seat permutations)\n\n{md}\n\n"
                 f"Repeatability (same seed reproduces the match): {'PASS' if ok else 'FAIL'}\n")
    print(md)
    print("repeatability:", "PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
