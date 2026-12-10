# Tournament results

All numbers: `python -m app.evaluation.tournament --matches 480` (same seeds -> same numbers). Every seating permutation of the policies is used
equally often (plain seat rotation would keep the same neighbours for each agent and bias a free-for-all).

## Free-for-all, 4 fighters, 480 matches
| policy | fights | win_rate_% | avg_survival_s | avg_damage_dealt | avg_damage_received | avg_eliminations | invalid_action_% | decision_ms |
|---|---|---|---|---|---|---|---|---|
| rule | 480 | 33.5 | 36.5 | 107.6 | 80.2 | 0.89 | 0.0 | 0.0028 |
| utility | 480 | 26.2 | 37.3 | 97.1 | 93.3 | 0.85 | 0.0 | 0.0155 |
| opponent | 480 | 25.4 | 39.8 | 102.2 | 94.8 | 0.85 | 0.0 | 0.0209 |
| random | 480 | 14.8 | 32.9 | 36.8 | 93.7 | 0.24 | 0.0 | 0.0077 |

## Free-for-all including the original `AggressiveAgent`, 240 matches
| policy | fights | win_rate_% | avg_survival_s | avg_damage_dealt | avg_damage_received | avg_eliminations | invalid_action_% | decision_ms |
|---|---|---|---|---|---|---|---|---|
| utility | 240 | 54.2 | 38.3 | 121.9 | 85.6 | 1.22 | 0.0 | 0.0151 |
| rule | 240 | 31.2 | 39.2 | 121.3 | 87.3 | 1.1 | 0.0 | 0.0025 |
| random | 240 | 14.2 | 35.4 | 50.0 | 93.8 | 0.28 | 0.0 | 0.0072 |
| aggressive | 240 | 0.4 | 12.5 | 55.2 | 100.0 | 0.1 | 0.0 | 0.0018 |

## Duels
| Duel (100 matches, seats swapped) | Result |
|---|---|
| aggressive vs random | aggressive 3.0% - random 97.0% |
| rule vs random | rule 100.0% - random 0.0% |
| aggressive vs rule | aggressive 0.0% - rule 100.0% |
| utility vs rule | utility 100.0% - rule 0.0% |
| opponent vs rule | opponent 100.0% - rule 0.0% |
| utility vs aggressive | utility 100.0% - aggressive 0.0% |
| opponent vs utility | opponent 52.0% - utility 48.0% |

## Repeatability
Same seed reproduces the same match exactly: **PASS**

## How to read this honestly
- Duels follow the expected ladder: random < rule-based < utility ~ opponent-aware. In duels the utility and opponent-aware agents beat the rule-based agent every time.
- In the 4-way free-for-all with `random`, `rule`, `utility` and `opponent` the ranking is less clear-cut: `rule` wins most (33.5%), `utility` and `opponent` are close behind (about 26%). A free-for-all has third-party effects that duels do not have; a plausible reason (not verified) is that fighters that spend time on defence let others finish each other off. In the table that includes the original `aggressive` agent, `utility` wins most (54%).
- `aggressive` (pure chase-and-attack, no defence) loses to `random` because the damage race is almost symmetric (checked in a traced duel) and `random` sometimes shields or guards, which decides it. This is a useful argument for the defend/evade/gadget actions of the strategy document.
- The `invalid_action_%` column is 0 for all built-in agents: they only submit legal actions. The metric matters for external / LLM agents.
- The learned weights (see learning_report.md) did **not** beat the hand-set defaults on held-out seeds.
