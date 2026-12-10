"""Opponent-aware agent: utility scoring + memory of what each opponent does."""
from app.agents.base_agent import AgentAction, ActionType, AgentObservation, OpponentObservation
from app.agents.utility_agent import UtilityAgent, Candidate


class OpponentAwareAgent(UtilityAgent):
    """
    Remembers, per opponent, how often it hit us (revenge target) and how often it guards
    (melee against a guarding fighter is mostly wasted: wait for its stamina to run out).
    Offers alliances to calm opponents when 3+ fighters remain and betrays a weak ally when profitable.
    """

    policy_name = "opponent"

    def __init__(self, fighter_id: str, seed: int | None = None, weights: dict | None = None):
        super().__init__(fighter_id, seed, weights)
        self.hits_taken: dict[str, int] = {}
        self.guard_seen: dict[str, int] = {}
        self.seen: dict[str, int] = {}
        self._events: set = set()
        self._last_tick = -1
        self._last_offer_time = -99.0

    def _learn(self, obs: AgentObservation) -> None:
        for e in obs.recent_events:
            key = (e["tick"], e["type"], e["actor"], e["target"])
            if key in self._events:
                continue
            self._events.add(key)
            if e["type"] == "attack" and e["target"] == self.fighter_id:
                self.hits_taken[e["actor"]] = self.hits_taken.get(e["actor"], 0) + 1
        if obs.tick != self._last_tick:
            self._last_tick = obs.tick
            for o in obs.opponents:
                self.seen[o.fighter_id] = self.seen.get(o.fighter_id, 0) + 1
                if o.is_guarding:
                    self.guard_seen[o.fighter_id] = self.guard_seen.get(o.fighter_id, 0) + 1
        if len(self._events) > 400:
            self._events = set(list(self._events)[-200:])

    def guard_ratio(self, fighter_id: str) -> float:
        return self.guard_seen.get(fighter_id, 0) / max(1, self.seen.get(fighter_id, 0))

    def tendency(self, fighter_id: str) -> str:
        """Human-readable summary of what we learned about an opponent."""
        if self.guard_ratio(fighter_id) > 0.35:
            return "defensive"
        if self.hits_taken.get(fighter_id, 0) >= 3:
            return "aggressive"
        return "unknown"

    def pick_target(self, obs, foes):
        forced = super().pick_target(obs, foes)
        if self.directive.get("target_id") == forced.fighter_id:
            return forced
        w = self.w
        best, best_score = forced, -1e9
        for o in foes:
            s = (w["w_vuln"] * (1 - o.health / o.max_health)
                 + w["w_close"] * (1 - min(o.distance, 20.0) / 20.0)
                 + (0.25 if o.fighter_id == self.cur_target else 0.0)
                 + 0.12 * min(self.hits_taken.get(o.fighter_id, 0), 6)       # revenge
                 - 0.8 * self.guard_ratio(o.fighter_id))                      # avoid guarders
            if s > best_score:
                best, best_score = o, s
        self.cur_target = best.fighter_id
        return best

    def modifiers(self, obs, target):
        m = {"attack": 1.0, "approach": 1.0}
        if target.is_guarding or self.guard_ratio(target.fighter_id) > 0.35:
            m["attack"] = 0.35
        return m

    def extra_candidates(self, obs, target, foes) -> list[Candidate]:
        out: list[Candidate] = []
        zero = {"S": 0.0, "A": 0.0, "P": 0.0, "T": 0.0, "C": 0.0}
        if obs.ally_id:
            ally = next((o for o in obs.opponents if o.allied), None)
            if (ally and ally.health / ally.max_health < 0.30 and obs.health / obs.max_health > 0.5
                    and ally.distance <= obs.attack_range and obs.attack_cooldown_remaining <= 0):
                out.append(("betray-weak-ally", AgentAction(ActionType.ATTACK, ally.fighter_id), dict(zero), 1.6))
        elif obs.alive_count >= 3 and not obs.alliance_offers and obs.time - self._last_offer_time >= 4.0:
            calm = [o for o in foes if self.hits_taken.get(o.fighter_id, 0) == 0]
            if calm and obs.health / obs.max_health < 0.8:
                c = min(calm, key=lambda o: o.distance)
                self._last_offer_time = obs.time
                out.append(("offer-alliance", AgentAction(ActionType.ALLY, c.fighter_id), dict(zero), 1.5))
        return out

    def decide(self, observation):
        self._learn(observation)
        return super().decide(observation)
