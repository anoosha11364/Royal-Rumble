# AI agents - design (follows the strategy document, sections 3.3, 4 and 9)

## 1. Decision loop (section 4.1)
observe -> interpret -> select target -> choose action -> **validate (Python)** -> apply -> repeat.
An agent only returns an `AgentAction`; `Simulation.validate_action` checks health, range, cooldown, bounds and legality, then applies it.
Interface: `BaseAgent.decide(observation) -> AgentAction` (`app/agents/base_agent.py`). Every agent also sets `self.reason`, shown in the HUD and logs.

## 2. Policies (progression of intelligence, section 4.2)
| Policy | File | Behaviour | Purpose |
|---|---|---|---|
| `aggressive` | `strategies.py` | the original agent: nearest target, attack when ready, else approach | simple reference (kept from the repo) |
| `random` | `strategies.py` | random **legal** action (weighted) | validates the environment, baseline |
| `rule` | `strategies.py` | leave zone > retreat/guard at low health > attack > shield when enemy close > chase > guard while recharging | reliable autonomous opponent |
| `utility` | `utility_agent.py` | scores every candidate action with the five-term formula | rational, explainable decisions |
| `opponent` | `opponent_aware.py` | utility + memory of opponents | adaptive, strategic behaviour |
| `learned` | `utility_agent.py` + `evaluation/tuning.py` | utility with weights learned by hill climbing | research extension |
| `llm` | `llm_agent.py` | LLM sets a high-level directive every 2 s, deterministic brain acts | optional external-model demonstration |
| `external` / `human` | `external.py` | action comes from MCP / Unity keyboard | external agents |

## 3. Utility scoring (section 4.4)
```
score(action) = w1*survival_value + w2*attack_opportunity + w3*positional_advantage - w4*incoming_threat - w5*resource_or_cooldown_cost
```
`need = (1 - health/max)^1.2`, `threat = sum over enemies of max(0, 1 - distance/6)` (capped at 2), `vulnerability = 1 - target_health/max`.
Candidates (only legal ones are generated): attack, approach, retreat, defend, shield, evade-escape, evade-close, wait. Incoming threat is
`threat * exposure(action) * (0.3 + need)` where exposure is 1.0 for approaching, 0.9 attacking, 0.3 defending, 0.35 retreating.
Hard safety rules before scoring: leave the danger zone, accept an alliance offer when hurt. Target choice mixes closeness and vulnerability with
stickiness (+0.25 for the current target) to avoid flip-flopping. Weights `w1..w5` are in `DEFAULT_WEIGHTS` (experimental parameters, not truths).
**Logging:** `agent.last_scores` holds the top-5 scored actions and `agent.reason` the chosen one, e.g. `defend (0.84)`.

## 4. Opponent-aware agent
Per opponent it remembers: hits taken from them (revenge bonus +0.12 per hit, max 6) and guard ratio (fraction of observed time spent guarding).
`tendency(id)` summarises it as `aggressive / defensive / unknown`. Against a guarding opponent the value of melee is multiplied by 0.35 (guard blocks 75%).
Alliance: offers one to a calm opponent when 3+ fighters remain and health < 80%; **betrays** an ally in range when the ally is below 30% health and itself above 50%.

## 5. LLM strategist (section 4.3)
The model never controls movement or physics. Prompt = compact JSON observation; reply must be `{"mode": aggressive|defensive|balanced, "target_id": id|null}`.
`parse_directive` validates strictly. On invalid output, wrong target, exception, or a reply slower than `max_latency`, the agent **falls back to the deterministic
utility brain** and counts a failure (`agent.failures`). `heuristic_llm` and `broken_llm` are stand-in models for tests and demos (no API key needed); a real model
is plugged in by passing any `Callable[[str], str]` as `llm=`.

## 6. Learning
`python -m app.evaluation.tuning` hill-climbs the utility weights using repeated simulations. Result on held-out seeds: no improvement over the defaults
(`results/learning_report.md`), so the weights were not adopted. This is reported as a negative result, not hidden.

## 7. MCP (section 3.4)
`app/mcp/server.py` exposes `get_observation`, `submit_action`, `get_match_status`, `get_recent_events` (+ `advance_match` for slow turn-based agents).
It talks to the simulation over HTTP, never to Unity. Seat an external fighter with `POST /api/v1/match {"policies":["external","utility","rule","opponent"]}`.

## 8. Evaluation (section 9)
`python -m app.evaluation.tournament --matches 480` reports win rate, survival time, damage dealt / received, eliminations, invalid-action rate, decision latency, and
checks repeatability (same seed -> identical match). All seating permutations are used equally often. Results and an honest reading: `results/tournament.md`.

## 9. Add your own agent
```python
from app.agents.base_agent import BaseAgent, AgentAction, ActionType
from app.agents.helpers import enemies, nearest
from app.agents import registry

class Hunter(BaseAgent):
    policy_name = "hunter"
    def decide(self, obs):
        t = nearest(enemies(obs))
        if t is None: return AgentAction(ActionType.WAIT)
        self.reason = "hunt the nearest"
        if t.distance <= obs.attack_range and obs.attack_cooldown_remaining <= 0:
            return AgentAction(ActionType.ATTACK, t.fighter_id)
        return AgentAction(ActionType.MOVE_TO_TARGET, t.fighter_id)

registry.AGENT_CLASSES["hunter"] = Hunter        # now usable as a policy name
```
