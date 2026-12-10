# Agents part: first "complete project" vs. this strategy-based version

| Topic | First version (separate `royalrumble/` package) | This version (`app/`, built on the team repo) |
|---|---|---|
| Foundation | own new engine, not connected to the repo | extends the repo's `Fighter`, `Arena`, `CombatSystem`, `Simulation`, `BaseAgent`, `AggressiveAgent`; the original 8 tests still pass |
| World | circular arena radius 10, x/y, 20 ticks per second | 20x20 rectangular arena, **x/z** (matches the Unity floor in the strategy document), time in seconds, `delta_time` 0.1 |
| Actions | `move/attack/shoot/guard/gadget/ally` as dicts | `move / move_to_target / attack / retreat / defend / evade / gadget(shield) / ally / wait` as typed `AgentAction`, with JSON form from section 5.2 of the document |
| Extra mechanics | ranged shot, mines, dash, circular zone | removed (the document says keep the first version focused); evade + shield + a shrinking **square** zone kept |
| Baseline | random actions, often illegal (about 32% invalid) | random **legal** actions (0% invalid), as the document describes |
| Utility agent | hand-made scores per action | the document's formula `w1*survival + w2*attack - ... ` with five explicit terms per action, full score table logged |
| Opponent-aware | revenge + guard memory | same idea, plus `tendency()` summary and tests that prove the adaptation |
| Learning | none | hill-climbing weight tuning with held-out validation (honest negative result) |
| LLM | none | optional strategist with strict JSON validation, latency limit and deterministic fallback |
| Validation | inside the engine | `Simulation.validate_action` with clear error messages, invalid-action counting, crash-safe agents |
| Interfaces | `/match/...` | versioned `/api/v1/...` with schema_version "1.0" + 4 MCP tools (+1 helper) |
| Events and metrics | basic | event log with positions, per-fighter statistics, bounded observation history, repeatability check |
| Evaluation | seats only rotated (this biased the first numbers; fixed later) | every seating permutation, metrics from section 9, repeatability test |
| Tests | 17 | 57 (rules, agents, API, evaluation) |

Why this matters: the first version was a quick, complete demo; this one follows the document phase by phase (3 simulation, 4 agents, 5 bridge, 6 MCP, 7 evaluation)
and fits the code the team already has, so the game developer can integrate it without a rewrite.
