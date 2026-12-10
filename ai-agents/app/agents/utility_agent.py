"""
Utility-based agent (strategy document section 4.4):

    score(action) = w1 * survival_value + w2 * attack_opportunity
                  + w3 * positional_advantage - w4 * incoming_threat
                  - w5 * resource_or_cooldown_cost

Every candidate action gets the five terms, the best score wins, and the full table is kept in
`last_scores` so a decision can always be explained.
"""
import json
import os

from app.agents.base_agent import (
    BaseAgent,
    AgentObservation,
    AgentAction,
    ActionType,
    OpponentObservation,
)
from app.agents.helpers import (
    can_attack,
    enemies,
    unit_away,
    unit_to_center,
    unit_towards,
    zone_margin,
)

GUARD_MIN_STAMINA = 10.0

DEFAULT_WEIGHTS = {
    "w_survival": 1.3,   # w1
    "w_attack": 1.0,     # w2
    "w_position": 0.8,   # w3
    "w_threat": 1.0,     # w4
    "w_cost": 0.6,       # w5
    "w_close": 1.8,      # target choice: preference for nearby opponents
    "w_vuln": 1.0,       # target choice: preference for weak opponents
}

# How exposed to enemy attacks the fighter stays after choosing each action (0 = safe, 1 = fully exposed)
EXPOSURE = {"attack": 0.9, "approach": 1.0, "retreat": 0.35, "defend": 0.3, "evade": 0.4,
            "shield": 0.5, "hold": 0.3, "wait": 1.0}

Candidate = tuple  # (label, AgentAction, terms dict, bonus)


class UtilityAgent(BaseAgent):
    policy_name = "utility"

    def __init__(self, fighter_id: str, seed: int | None = None, weights: dict | None = None):
        super().__init__(fighter_id, seed)
        self.w = dict(DEFAULT_WEIGHTS)
        if weights:
            self.w.update(weights)
        self.last_scores: list[tuple[float, str]] = []
        self.cur_target: str | None = None
        self.directive: dict = {}        # optional high-level hint (used by the LLM strategist)

    # ---------------------------------------------------------------- hooks
    def effective_weights(self) -> dict:
        w = dict(self.w)
        mode = self.directive.get("mode")
        if mode == "aggressive":
            w["w_attack"] *= 1.3; w["w_survival"] *= 0.7
        elif mode == "defensive":
            w["w_attack"] *= 0.8; w["w_survival"] *= 1.4
        return w

    def pick_target(self, obs: AgentObservation, foes: list[OpponentObservation]) -> OpponentObservation:
        forced = self.directive.get("target_id")
        for o in foes:
            if forced and o.fighter_id == forced:
                return o
        w = self.w

        def score(o: OpponentObservation) -> float:
            return (w["w_vuln"] * (1 - o.health / o.max_health)
                    + w["w_close"] * (1 - min(o.distance, 20.0) / 20.0)
                    + (0.25 if o.fighter_id == self.cur_target else 0.0))   # stickiness: no target flip-flopping

        best = max(foes, key=score)
        self.cur_target = best.fighter_id
        return best

    def modifiers(self, obs: AgentObservation, target: OpponentObservation) -> dict:
        return {"attack": 1.0, "approach": 1.0}

    def extra_candidates(self, obs: AgentObservation, target: OpponentObservation,
                         foes: list[OpponentObservation]) -> list[Candidate]:
        return []

    # ------------------------------------------------------------- decision
    def decide(self, observation: AgentObservation) -> AgentAction:
        obs = observation
        w = self.effective_weights()

        if (obs.alliance_offers and not obs.ally_id and obs.alive_count >= 3
                and obs.health < 0.9 * obs.max_health):
            self.reason = "accept alliance offer"
            return AgentAction(ActionType.ALLY, obs.alliance_offers[0])

        margin = zone_margin(obs)
        if obs.zone_active and margin < 0.8:
            ux, uz = unit_to_center(obs)
            self.reason = "leave danger zone"
            return AgentAction(ActionType.MOVE, dx=ux, dz=uz)

        foes = enemies(obs)
        if not foes:
            self.reason = "no enemies"
            return AgentAction(ActionType.WAIT)

        t = self.pick_target(obs, foes)
        d = t.distance
        hp_frac = obs.health / obs.max_health
        need = (1 - hp_frac) ** 1.2                                   # survival need 0..1
        threat = min(2.0, sum(max(0.0, 1 - o.distance / 6.0) for o in foes))
        vuln = 1 - t.health / t.max_health
        stamina_frac = obs.stamina / 100.0
        mod = self.modifiers(obs, t)
        ux, uz = unit_towards(obs, t)
        ax, az = unit_away(obs, t)
        cx, cz = unit_to_center(obs)
        zone_pressure = 0.0 if not obs.zone_active else max(0.0, min(2.0, 2.0 - margin / 1.5))

        def terms(label: str, S=0.0, A=0.0, P=0.0, C=0.0) -> dict:
            T = threat * EXPOSURE[label.split("-")[0]] * (0.3 + need)
            return {"S": S, "A": A, "P": P, "T": T, "C": C}

        cands: list[Candidate] = []
        if can_attack(obs, t):
            cands.append(("attack", AgentAction(ActionType.ATTACK, t.fighter_id),
                          terms("attack", S=0.15, A=(1.0 + 0.8 * vuln) * mod["attack"], P=0.3, C=0.1), 0.0))
        cands.append(("approach", AgentAction(ActionType.MOVE_TO_TARGET, t.fighter_id),
                      terms("approach", A=(0.45 + 0.04 * min(d, 10.0) + 0.3 * vuln) * mod["approach"],
                            P=0.25 + 0.3 * zone_pressure * (ux * cx + uz * cz)), 0.0))
        cands.append(("retreat", AgentAction(ActionType.RETREAT, t.fighter_id),
                      terms("retreat", S=0.7 * max(0.0, need - 0.3) * 2.0,
                            P=0.1 + 0.3 * zone_pressure * (ax * cx + az * cz)), 0.0))
        if obs.stamina >= GUARD_MIN_STAMINA and d < 4.0:
            direction = (ax, az) if need > 0.5 else (0.0, 0.0)
            hold_bonus = 0.5 if (d <= obs.attack_range + 0.4 and obs.attack_cooldown_remaining > 0) else 0.0
            cands.append(("defend", AgentAction(ActionType.DEFEND, dx=direction[0], dz=direction[1]),
                          terms("defend", S=0.8 * (0.3 + need), A=hold_bonus,
                                C=0.25 * (1 - stamina_frac) + 0.1), 0.0))
        if obs.shield_cooldown_remaining <= 0 and threat > 0.35:
            cands.append(("shield", AgentAction(ActionType.GADGET, gadget="shield"),
                          terms("shield", S=0.9 * (0.5 + need), C=0.6), 0.0))
        if obs.evade_cooldown_remaining <= 0:
            if need > 0.5 and threat > 0.3:
                cands.append(("evade-escape", AgentAction(ActionType.EVADE, dx=ax, dz=az),
                              terms("evade", S=0.95, C=0.5), 0.0))
            elif d > 5.5:
                cands.append(("evade-close", AgentAction(ActionType.EVADE, dx=ux, dz=uz),
                              terms("evade", A=0.55, P=0.3, C=0.5), 0.0))
        cands.extend(self.extra_candidates(obs, t, foes))
        cands.append(("wait", AgentAction(ActionType.WAIT), terms("wait"), 0.05))

        scored = []
        for label, action, tm, bonus in cands:
            score = (w["w_survival"] * tm["S"] + w["w_attack"] * tm["A"] + w["w_position"] * tm["P"]
                     - w["w_threat"] * tm["T"] - w["w_cost"] * tm["C"] + bonus
                     + self.rng.random() * 1e-4)                     # deterministic tie-break
            scored.append((score, label, action))
        scored.sort(key=lambda s: -s[0])
        self.last_scores = [(round(s, 3), n) for s, n, _ in scored[:5]]
        self.reason = f"{scored[0][1]} ({scored[0][0]:.2f})"
        return scored[0][2]


class LearnedUtilityAgent(UtilityAgent):
    """Utility agent whose weights were learned by repeated simulation (see app/evaluation/tuning.py)."""

    policy_name = "learned"
    WEIGHTS_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "data", "utility_weights.json")

    def __init__(self, fighter_id: str, seed: int | None = None, weights: dict | None = None):
        learned = {}
        path = os.path.abspath(self.WEIGHTS_FILE)
        if weights is None and os.path.exists(path):
            with open(path) as fh:
                learned = json.load(fh)
        super().__init__(fighter_id, seed, weights or learned)
