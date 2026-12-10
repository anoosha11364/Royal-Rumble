"""
Optional LLM strategist (strategy document section 4.3).

The LLM never moves a fighter or touches physics. At a slow interval it receives a COMPACT observation and
returns a high-level directive  {"mode": "aggressive|defensive|balanced", "target_id": "<id or null>"}.
A deterministic UtilityAgent turns that directive into legal low-level actions every tick, and is also the
fallback when the model is unavailable, too slow, or returns something invalid.
"""
import json
import time
from typing import Callable

from app.agents.base_agent import AgentAction, AgentObservation, BaseAgent
from app.agents.utility_agent import UtilityAgent

MODES = ("aggressive", "defensive", "balanced")

PROMPT = (
    "You are the strategist of a fighter in a battle arena. Reply with ONLY one JSON object: "
    '{{"mode": "aggressive" | "defensive" | "balanced", "target_id": "<opponent id or null>"}}.\n'
    "Observation: {obs}"
)


def compact_observation(obs: AgentObservation) -> str:
    """Small, token-cheap view of the match for a language model."""
    data = {
        "me": {"hp": round(obs.health), "stamina": round(obs.stamina), "guarding": obs.is_guarding,
               "shield": round(obs.shield), "attack_ready": obs.attack_cooldown_remaining <= 0},
        "opponents": [{"id": o.fighter_id, "hp": round(o.health), "dist": round(o.distance, 1),
                       "guarding": o.is_guarding, "allied": o.allied} for o in obs.opponents],
        "zone_active": obs.zone_active, "alive": obs.alive_count, "time": round(obs.time),
    }
    return json.dumps(data, separators=(",", ":"))


def parse_directive(text: str, valid_targets: set[str]) -> dict:
    """Strictly validate the model output. Raises ValueError if anything is wrong."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in reply")
    data = json.loads(text[start:end + 1])
    mode = data.get("mode", "balanced")
    if mode not in MODES:
        raise ValueError(f"invalid mode {mode!r}")
    target = data.get("target_id")
    if target is not None and target not in valid_targets:
        raise ValueError(f"invalid target_id {target!r}")
    return {"mode": mode, "target_id": target}


class LLMStrategistAgent(BaseAgent):
    policy_name = "llm"

    def __init__(self, fighter_id: str, seed: int | None = None,
                 llm: Callable[[str], str] | None = None,
                 decision_interval: float = 2.0, max_latency: float = 3.0):
        super().__init__(fighter_id, seed)
        self.llm = llm
        self.decision_interval = decision_interval
        self.max_latency = max_latency
        self.brain = UtilityAgent(fighter_id, seed)      # deterministic fallback + low-level controller
        self._last_query = -1e9
        self.calls = 0
        self.failures = 0
        self.last_error = ""

    def _consult(self, obs: AgentObservation) -> None:
        self._last_query = obs.time
        self.calls += 1
        try:
            t0 = time.perf_counter()
            reply = self.llm(PROMPT.format(obs=compact_observation(obs)))
            if time.perf_counter() - t0 > self.max_latency:
                raise TimeoutError("model answered too slowly")
            self.brain.directive = parse_directive(reply, {o.fighter_id for o in obs.opponents})
            self.last_error = ""
        except Exception as exc:                  # any problem -> keep playing with the deterministic brain
            self.failures += 1
            self.last_error = str(exc)[:60]
            self.brain.directive = {}

    def decide(self, observation: AgentObservation) -> AgentAction:
        if self.llm is not None and observation.time - self._last_query >= self.decision_interval:
            self._consult(observation)
        action = self.brain.decide(observation)
        tag = self.brain.directive.get("mode") or ("fallback" if self.llm else "no-llm")
        self.reason = f"llm[{tag}] {self.brain.reason}"
        return action


# ---- tiny stand-in models so the whole pipeline can be tested and demonstrated without an API key ----
def heuristic_llm(prompt: str) -> str:
    """A fake 'LLM': defensive when weak, aggressive when strong, targets the weakest opponent."""
    data = json.loads(prompt[prompt.index("Observation: ") + len("Observation: "):])
    hp = data["me"]["hp"]
    mode = "defensive" if hp < 40 else ("aggressive" if hp > 70 else "balanced")
    opp = [o for o in data["opponents"] if not o["allied"]]
    target = min(opp, key=lambda o: o["hp"])["id"] if opp else None
    return json.dumps({"mode": mode, "target_id": target})


def broken_llm(prompt: str) -> str:
    return "I think you should attack! (this is not JSON)"
